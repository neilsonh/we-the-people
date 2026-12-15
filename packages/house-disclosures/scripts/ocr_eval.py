import argparse
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from house_disclosures import parse  # noqa: E402


def index():
    out = {}
    for z in (ROOT / "samples" / "index").glob("*FD.zip"):
        with zipfile.ZipFile(z) as zf:
            root = ET.fromstring(zf.read(next(n for n in zf.namelist() if n.endswith(".xml"))).decode("utf-8-sig"))
        for m in root.iter("Member"):
            out[(m.findtext("DocID") or "").strip()] = {
                k: (m.findtext(k) or "").strip() for k in ("First", "Last", "StateDst")
            }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "reports" / "ocr.json")
    args = ap.parse_args()
    idx = index()
    stats = {
        "files": 0,
        "name_found": 0,
        "name_correct": 0,
        "sd_found": 0,
        "sd_correct": 0,
        "with_rows": 0,
        "rows": 0,
        "rows_with_ticker": 0,
        "rows_with_date": 0,
        "rows_with_amount": 0,
        "rows_with_tx": 0,
    }
    per_file = []
    for pdf in sorted(args.folder.rglob("*.pdf")):
        f = parse(pdf, ocr=True)
        o = f.ocr or {}
        truth = idx.get(pdf.stem, {})
        h = o.get("header", {})
        stats["files"] += 1
        name = h.get("name", {}).get("value", "")
        last = truth.get("Last", "")
        ok_name = bool(last) and last.lower() in name.lower()
        sd = h.get("state_district", {}).get("value")
        stats["name_found"] += bool(name)
        stats["name_correct"] += ok_name
        stats["sd_found"] += bool(sd)
        stats["sd_correct"] += bool(sd) and sd == truth.get("StateDst")
        rows = o.get("candidate_rows", [])
        stats["with_rows"] += bool(rows)
        stats["rows"] += len(rows)
        stats["rows_with_ticker"] += sum(1 for r in rows if r["ticker"])
        stats["rows_with_date"] += sum(1 for r in rows if r["dates"])
        stats["rows_with_amount"] += sum(1 for r in rows if r["amount"])
        stats["rows_with_tx"] += sum(1 for r in rows if r["transaction"])
        per_file.append(
            {
                "doc": pdf.stem,
                "truth": truth,
                "name": name,
                "name_ok": ok_name,
                "sd": sd,
                "rows": len(rows),
                "pages": o.get("pages"),
                "warnings": f.warnings,
            }
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"stats": stats, "files": per_file}, indent=1))
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
