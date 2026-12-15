from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import check
from .parse import parse


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="house-disclosures", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parse", help="parse one PDF and print JSON")
    p.add_argument("pdf", type=Path)
    p.add_argument("--ocr", action="store_true", help="OCR scanned paper filings (needs Tesseract)")
    p.add_argument("--compact", action="store_true", help="one line of JSON")
    c = sub.add_parser("check", help="run invariant checks over every PDF under the given folders")
    c.add_argument("folders", type=Path, nargs="+")
    c.add_argument("--ocr", action="store_true")
    c.add_argument("--json", type=Path, help="also write the full report (every failure) as JSON here")
    c.add_argument("--limit", type=int, default=200, help="failing files to list in the summary")
    args = ap.parse_args(argv)
    if args.cmd == "parse":
        filing = parse(args.pdf, ocr=args.ocr)
        json.dump(filing.to_dict(), sys.stdout, indent=None if args.compact else 2, ensure_ascii=False)
        print()
        return 0
    report = check.run(args.folders, ocr=args.ocr, progress=lambda m: print(m, file=sys.stderr, flush=True))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1))
    print(check.markdown(report, limit=args.limit))
    return 0 if not report["failing"] else 1


if __name__ == "__main__":
    sys.exit(main())
