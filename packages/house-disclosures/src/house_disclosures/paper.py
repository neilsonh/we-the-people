from __future__ import annotations

import csv
import io
import re
import shutil
import statistics
import subprocess
import tempfile
from pathlib import Path

from .models import Filing
from .values import find_ticker, parse_bracket, parse_date

DATE = re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b")
STATE_DISTRICT = re.compile(r"\b([A-Z]{2})[\s\-]?(\d{1,2}|AL)\b")
AMOUNT = re.compile(r"\$?\s?[\d,]{4,}\s*-\s*\$?\s?[\d,]{4,}|over\s*\$?\s?[\d,]{4,}", re.I)
TX = re.compile(r"(?<![A-Za-z])(P|S|E|S\s*\(partial\))(?![A-Za-z])")
SCALE = 300 / 72
STATES = set(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
    "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR GU VI AS MP".split()
)


class OcrUnavailable(RuntimeError):
    pass


def _tesseract() -> str:
    exe = shutil.which("tesseract")
    if not exe:
        raise OcrUnavailable("tesseract is not installed (macOS: brew install tesseract)")
    return exe


def _rotation(exe: str, png: Path, img) -> int:
    out = subprocess.run([exe, str(png), "-", "--psm", "0"], capture_output=True, text=True)
    text = out.stdout + out.stderr
    m = re.search(r"Rotate:\s*(\d+)", text)
    c = re.search(r"Orientation confidence:\s*([\d.]+)", text)
    if m and c and float(c.group(1)) >= 3:
        return int(m.group(1))
    small = img.reduce(2)
    best, best_score = 0, -1.0
    for rot in (0, 90, 180, 270):
        trial = png.with_name(png.stem + f"-r{rot}.png")
        small.rotate(-rot, expand=True).save(trial)
        score = sum(w["conf"] for w in _words(exe, trial, "4") if len(w["text"]) >= 3 and w["text"].isalpha())
        if score > best_score:
            best, best_score = rot, score
    return best


def _words(exe: str, png: Path, psm: str = "3") -> list[dict]:
    out = subprocess.run([exe, str(png), "-", "--psm", psm, "tsv"], capture_output=True, text=True, check=True)
    rows = csv.DictReader(io.StringIO(out.stdout), delimiter="\t", quoting=csv.QUOTE_NONE)
    words = []
    for r in rows:
        text = (r.get("text") or "").strip()
        if text and r.get("conf") not in (None, "-1"):
            words.append(
                {
                    "text": text,
                    "conf": float(r["conf"]),
                    "line": (r["block_num"], r["par_num"], r["line_num"]),
                    "x": int(r["left"]),
                    "y": int(r["top"]),
                }
            )
    return words


def _lines(words: list[dict]) -> list[dict]:
    grouped: dict = {}
    for w in words:
        grouped.setdefault(w["line"], []).append(w)
    out = []
    for ws in grouped.values():
        ws.sort(key=lambda w: w["x"])
        out.append({"text": " ".join(w["text"] for w in ws), "words": ws, "y": min(w["y"] for w in ws)})
    return sorted(out, key=lambda line: line["y"])


def _conf(words: list[dict], needle: str) -> float:
    parts = needle.split()
    hits = [w["conf"] for w in words if any(p in w["text"] or w["text"] in p for p in parts)]
    return round(statistics.mean(hits) / 100, 2) if hits else 0.0


def ocr_filing(data: bytes, filing: Filing, max_pages: int = 20) -> Filing:
    try:
        import pypdfium2 as pdfium
    except ImportError as e:
        filing.warnings.append(f"OCR needs pypdfium2 (pip install house-disclosures[ocr]): {e}")
        return filing
    try:
        exe = _tesseract()
    except OcrUnavailable as e:
        filing.warnings.append(str(e))
        return filing
    doc = pdfium.PdfDocument(data)
    pages = []
    with tempfile.TemporaryDirectory() as tmp:
        for n, page in enumerate(doc, start=1):
            if n > max_pages:
                filing.warnings.append(f"OCR stopped after {max_pages} pages")
                break
            img = page.render(scale=SCALE, grayscale=True).to_pil()
            png = Path(tmp) / f"p{n}.png"
            img.save(png)
            rot = _rotation(exe, png, img)
            if rot:
                img.rotate(-rot, expand=True).save(png)
            words = _words(exe, png)
            pages.append(
                {
                    "page": n,
                    "rotation": rot,
                    "lines": _lines(words),
                    "mean_conf": round(statistics.mean([w["conf"] for w in words]) / 100, 2) if words else 0.0,
                }
            )
    filing.ocr = _extract(pages, filing)
    filing.needs_review = True
    return filing


def _field(value, conf, page):
    return {"value": value, "confidence": conf, "page": page}


def _extract(pages: list[dict], filing: Filing) -> dict:
    header: dict = {}
    rows = []
    for p in pages:
        for i, line in enumerate(p["lines"]):
            t = line["text"]
            if "name" not in header and re.match(r"^\W*name\s*[:;.]", t, re.I):
                value = re.sub(r"^\W*name\s*[:;.]\s*", "", t, flags=re.I).split("|")[0].strip()
                value = re.split(r"\s{2,}|OFFICE TELEPHONE", value)[0].strip()
                if not value and i + 1 < len(p["lines"]):
                    value = p["lines"][i + 1]["text"].strip()
                if value:
                    header["name"] = _field(value, _conf(line["words"], value), p["page"])
            if "state_district" not in header and re.search(r"State/?District|District", t, re.I):
                m = next((m for m in STATE_DISTRICT.finditer(t) if m.group(1) in STATES), None)
                if m:
                    sd = m.group(1) + (m.group(2).zfill(2) if m.group(2).isdigit() else m.group(2))
                    header["state_district"] = _field(sd, _conf(line["words"], m.group(0)), p["page"])
            dates = [_iso(m) for m in DATE.finditer(t)]
            dates = [d for d in dates if d]
            ticker = find_ticker(t)
            if not dates and not ticker:
                continue
            if "example" in t.lower():
                continue
            if re.search(r"sign|date of report|filed", t, re.I) and "signature_date" not in header:
                header["signature_date"] = _field(dates[-1], _conf(line["words"], t), p["page"])
                continue
            amount = AMOUNT.search(t)
            lo = hi = None
            if amount:
                lo, hi, bad = parse_bracket(amount.group(0) if "$" in amount.group(0) else "$" + amount.group(0))
                if bad:
                    lo = hi = None
            tx = TX.search(t)
            rows.append(
                {
                    "page": p["page"],
                    "text": t,
                    "line_confidence": round(statistics.mean(w["conf"] for w in line["words"]) / 100, 2),
                    "dates": [_field(d, _conf(line["words"], d), p["page"]) for d in dates],
                    "ticker": _field(find_ticker(t), _conf(line["words"], find_ticker(t) or ""), p["page"])
                    if find_ticker(t)
                    else None,
                    "transaction": _field(tx.group(1), _conf(line["words"], tx.group(1)), p["page"]) if tx else None,
                    "amount": _field([lo, hi], _conf(line["words"], amount.group(0)), p["page"])
                    if lo is not None
                    else None,
                    "needs_review": True,
                }
            )
    if "name" in header and not filing.filer_name:
        filing.filer_name = header["name"]["value"]
    if "state_district" in header and not filing.state_district:
        filing.state_district = header["state_district"]["value"]
    return {
        "engine": "tesseract",
        "pages": [{"page": p["page"], "rotation": p["rotation"], "mean_confidence": p["mean_conf"]} for p in pages],
        "header": header,
        "candidate_rows": rows,
        "note": "preview: rows are OCR lines containing dates; check-mark grids (owner, type, amount) are not read yet",
    }


def _iso(m) -> str | None:
    mo, d, y = m.group(1), m.group(2), m.group(3)
    if len(y) == 2:
        y = "20" + y
    iso, bad = parse_date(f"{mo}/{d}/{y}")
    return None if bad else iso
