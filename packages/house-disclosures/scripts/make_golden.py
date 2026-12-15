import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from house_disclosures import parse  # noqa: E402
from house_disclosures.golden import HEADER_FIELDS, HOLDING_FIELDS, TRADE_FIELDS, find_pdf  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
MAX_ROWS = 30


def pick(rows):
    if len(rows) <= MAX_ROWS:
        return list(range(len(rows)))
    keep = {i for i, r in enumerate(rows) if r["warnings"]}
    keep |= {0, 1, 2, len(rows) - 1}
    for i in range(1, len(rows)):
        if len(keep) >= MAX_ROWS:
            break
        if rows[i]["page"] != rows[i - 1]["page"]:
            keep |= {i - 1, i}
    return sorted(keep)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docs", nargs="+")
    ap.add_argument("--dirs", nargs="*", default=[], type=Path)
    ap.add_argument("--copy-under", type=int, default=150_000)
    args = ap.parse_args()
    (FIX / "golden").mkdir(parents=True, exist_ok=True)
    (FIX / "pdfs").mkdir(parents=True, exist_ok=True)
    for spec in args.docs:
        doc, _, reason = spec.partition(":")
        pdf = find_pdf(doc, FIX, args.dirs + [ROOT / "samples"])
        if pdf is None:
            print(f"{doc}: not found")
            continue
        f = parse(pdf).to_dict()
        rows = f["trades"] if f["kind"] == "ptr" else f["holdings"]
        fields = TRADE_FIELDS if f["kind"] == "ptr" else HOLDING_FIELDS
        idx = pick(rows)
        fixture = {
            "doc_id": doc,
            "kind": f["kind"],
            "reason": reason,
            "verified": False,
            "pdf_in_repo": pdf.stat().st_size < args.copy_under,
            "header": {k: f[k] for k in HEADER_FIELDS},
            "row_count": len(rows),
            "rows": [{"index": i, "page": rows[i]["page"], **{k: rows[i][k] for k in fields}} for i in idx],
        }
        if f["kind"] == "annual":
            fixture["schedules"] = {
                name: [{"index": i, "page": r["page"], "cells": r["cells"]} for i, r in enumerate(rs)][:MAX_ROWS]
                for name, rs in f["schedules"].items()
                if name not in ("assets_and_unearned_income",) and rs
            }
            fixture["schedule_counts"] = {name: len(rs) for name, rs in f["schedules"].items()}
        if fixture["pdf_in_repo"] and pdf.parent != FIX / "pdfs":
            shutil.copy(pdf, FIX / "pdfs" / pdf.name)
        out = FIX / "golden" / f"{doc}.json"
        if out.exists() and json.loads(out.read_text()).get("verified"):
            print(f"{doc}: already verified, not overwritten")
            continue
        out.write_text(json.dumps(fixture, indent=1, ensure_ascii=False) + "\n")
        print(f"{doc}: {f['kind']} {len(rows)} rows, {len(idx)} in fixture, {pdf.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
