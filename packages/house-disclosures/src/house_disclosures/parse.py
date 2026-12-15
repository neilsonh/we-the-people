from __future__ import annotations

import re
from pathlib import Path

from .layout import PdfInput, lines, open_pdf, page_spans, text_of
from .models import Filing
from .values import parse_date

SIGNED = re.compile(r"Digitally Signed:\s*(.*?)\s*,\s*(\d{1,2}/\d{1,2}/\d{4})")
FILING_ID = re.compile(r"Filing ID #\s*(\d+)")
MIN_TEXT_CHARS = 200


def parse(pdf: PdfInput, ocr: bool = False) -> Filing:
    try:
        reader = open_pdf(pdf)
        pages, failed = page_spans(reader)
    except Exception as e:
        return Filing(kind="unknown", warnings=[f"could not read PDF: {type(e).__name__}: {e}"])
    filing = Filing(kind="unknown", pages=len(pages))
    filing.warnings += [f"page {n} unreadable: {err}" for n, err in failed]
    all_lines = [text_of(line) for spans in pages for line in lines(spans)]
    chars = sum(len(t) for t in all_lines)
    if chars < MIN_TEXT_CHARS:
        filing.kind = "paper"
        filing.needs_review = True
        if ocr:
            from .paper import ocr_filing

            return ocr_filing(_bytes(pdf), filing)
        filing.warnings.append("scanned paper filing (no text layer); run with ocr=True to attempt OCR")
        return filing
    _header(all_lines, filing)
    joined = "\n".join(all_lines)
    if filing.filing_type:
        filing.kind = "annual"
    elif "Periodic Transaction Report" in joined or ("STOCK Act" in joined and "Notification" in joined):
        filing.kind = "ptr"
    elif re.search(r"Filing Type:\s*\S", joined) or "S A: A" in joined:
        filing.kind = "annual"
    elif any("Notification" in t and "Transaction" in t for t in all_lines):
        filing.kind = "ptr"
    if filing.kind == "ptr":
        from .ptr import parse_ptr

        return parse_ptr(pages, filing)
    if filing.kind == "annual":
        from .annual import parse_annual

        return parse_annual(pages, filing)
    filing.warnings.append("unrecognised layout")
    return filing


def _bytes(pdf: PdfInput) -> bytes:
    if isinstance(pdf, (bytes, bytearray)):
        return bytes(pdf)
    if isinstance(pdf, (str, Path)):
        return Path(pdf).read_bytes()
    pdf.seek(0)
    return pdf.read()


def _header(all_lines: list[str], filing: Filing) -> None:
    for t in all_lines:
        if filing.filing_id is None and (m := FILING_ID.search(t)):
            filing.filing_id = m.group(1)
        for key, attr in (
            ("Name:", "filer_name"),
            ("Status:", "filer_status"),
            ("State/District:", "state_district"),
            ("Filing Type:", "filing_type"),
        ):
            if t.startswith(key) and getattr(filing, attr) is None:
                value = t[len(key) :].strip()
                setattr(filing, attr, value or None)
        if t.startswith("Filing Year:") and filing.filing_year is None:
            y = re.search(r"\d{4}", t)
            filing.filing_year = int(y.group()) if y else None
        if filing.filing_date is None and (m := SIGNED.search(t)):
            filing.filing_date, w = parse_date(m.group(2))
            if w:
                filing.warnings.append(f"signature date {w}: {m.group(2)!r}")
        if filing.filing_date is None and t.startswith("Filing Date:"):
            filing.filing_date, _ = parse_date(t[len("Filing Date:") :].strip())
    if filing.filing_date is None:
        filing.warnings.append("no signature date found")
