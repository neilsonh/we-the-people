from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Union

from pypdf import PdfReader

PdfInput = Union[str, Path, bytes, bytearray, io.IOBase]

_NUL = re.compile(r"\x00+")
_SPACES = re.compile(r"\s+")


@dataclass
class Span:
    page: int
    x: float
    y: float
    text: str
    size: float
    bold: bool
    small_caps: bool

    def __repr__(self):
        return f"<{self.page}:{self.x:.0f},{self.y:.0f} {self.text!r}>"


def _mul(a, b):
    return [
        a[0] * b[0] + a[1] * b[2],
        a[0] * b[1] + a[1] * b[3],
        a[2] * b[0] + a[3] * b[2],
        a[2] * b[1] + a[3] * b[3],
        a[4] * b[0] + a[5] * b[2] + b[4],
        a[4] * b[1] + a[5] * b[3] + b[5],
    ]


def open_pdf(pdf: PdfInput) -> PdfReader:
    if isinstance(pdf, (bytes, bytearray)):
        return PdfReader(io.BytesIO(bytes(pdf)))
    if isinstance(pdf, (str, Path)):
        return PdfReader(str(pdf))
    return PdfReader(pdf)


def page_spans(reader: PdfReader) -> tuple[list[list[Span]], list[tuple[int, str]]]:
    pages = []
    failed: list[tuple[int, str]] = []
    for number, page in enumerate(reader.pages, start=1):
        height = float(page.mediabox.height)
        spans: list[Span] = []

        def visit(text, cm, tm, font, size, _spans=spans, _n=number, _h=height):
            if not text or not text.strip():
                return
            m = _mul(tm, cm)
            scale = (m[2] ** 2 + m[3] ** 2) ** 0.5 or 1.0
            base = (font or {}).get("/BaseFont", "") if hasattr(font, "get") else ""
            raw = text.replace("\r", " ").replace("\n", " ")
            clean = _SPACES.sub(" ", _NUL.sub("", raw)).strip()
            if not clean:
                return
            _spans.append(
                Span(
                    _n,
                    round(m[4], 1),
                    round(_h - m[5], 1),
                    clean,
                    round(size * scale, 1),
                    "Bold" in str(base),
                    "\x00" in raw,
                )
            )

        try:
            page.extract_text(visitor_text=visit)
        except Exception as e:
            failed.append((number, f"{type(e).__name__}: {e}"))
        pages.append(spans)
    return pages, failed


def lines(spans: list[Span], tolerance: float = 2.0) -> list[list[Span]]:
    out: list[list[Span]] = []
    for s in sorted(spans, key=lambda s: (s.y, s.x)):
        if out and abs(out[-1][0].y - s.y) <= tolerance:
            out[-1].append(s)
        else:
            out.append([s])
    return [sorted(line, key=lambda s: s.x) for line in out]


def text_of(spans: list[Span]) -> str:
    return _SPACES.sub(" ", " ".join(s.text for s in spans)).strip()
