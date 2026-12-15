import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import pypdfium2 as pdfium

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from house_disclosures import parse  # noqa: E402
from house_disclosures.check import iter_pdfs  # noqa: E402

WORD = re.compile(r"[A-Za-z0-9]+")


def page_texts(path):
    doc = pdfium.PdfDocument(str(path))
    out = []
    for page in doc:
        tp = page.get_textpage()
        out.append(tp.get_text_range())
        tp.close()
        page.close()
    doc.close()
    return out


def words_in_order(needle, hay_words):
    want = [w.lower() for w in WORD.findall(needle)]
    i = 0
    for w in hay_words:
        if i < len(want) and w == want[i]:
            i += 1
    return i == len(want)


def mdy(iso):
    d = date.fromisoformat(iso)
    return {
        f"{d.month:02d}/{d.day:02d}/{d.year}",
        f"{d.month}/{d.day}/{d.year}",
        f"{d.month:02d}/{d.day}/{d.year}",
        f"{d.month}/{d.day:02d}/{d.year}",
    }


def check_file(path):
    f = parse(path)
    texts = page_texts(path)
    problems = []
    rows = [("trade", r) for r in f.trades] + [("holding", r) for r in f.holdings]
    for n, (kind, r) in enumerate(rows, 1):
        hay = " ".join(texts[r.page - 1 : r.page + 1])
        hay_words = [w.lower() for w in WORD.findall(hay)]
        compact = re.sub(r"\s+", "", hay)
        if r.asset and not words_in_order(r.asset, hay_words):
            problems.append(f"{kind} {n} p{r.page}: asset words not found in order: {r.asset[:70]!r}")
        if kind == "trade":
            for label, iso in (("trade date", r.trade_date), ("notification date", r.notification_date)):
                if iso and not any(s in compact for s in mdy(iso)):
                    problems.append(f"{kind} {n} p{r.page}: {label} {iso} not on page")
            figures = re.findall(r"\$[\d,]+(?:\.\d\d)?", r.amount_text)
        else:
            figures = re.findall(r"\$[\d,]+(?:\.\d\d)?", r.value_text + " " + r.income_text)
        for fig in figures:
            if fig not in compact:
                problems.append(f"{kind} {n} p{r.page}: amount figure {fig} not on page")
    return {"file": str(path), "kind": f.kind, "rows": len(rows), "problems": problems}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path("reports/crosscheck.json"))
    args = ap.parse_args()
    results = [check_file(p) for p in iter_pdfs(args.paths)]
    bad = [r for r in results if r["problems"]]
    rows = sum(r["rows"] for r in results)
    bad_rows = sum(len(r["problems"]) for r in results)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "files": len(results),
                "rows": rows,
                "files_with_problems": len(bad),
                "problems": bad_rows,
                "failing": bad,
            },
            indent=1,
        )
    )
    print(f"files {len(results)}, rows {rows}, files with problems {len(bad)}, problems {bad_rows}")
    for r in bad[:40]:
        print(Path(r["file"]).name, r["problems"][:3])


if __name__ == "__main__":
    main()
