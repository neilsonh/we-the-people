import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from house_disclosures.golden import find_pdf, load_fixtures, score  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", nargs="*", default=[], type=Path)
    ap.add_argument("--fixtures", type=Path, default=ROOT / "tests" / "fixtures")
    args = ap.parse_args()
    total: dict = {}
    misses = []
    docs = skipped = 0
    for fx in load_fixtures(args.fixtures):
        pdf = find_pdf(fx["doc_id"], args.fixtures, args.dirs + [ROOT / "samples"])
        if pdf is None:
            skipped += 1
            continue
        docs += 1
        r = score(fx, pdf)
        for k, (ok, n) in r["tally"].items():
            t = total.setdefault(k, [0, 0])
            t[0] += ok
            t[1] += n
        misses += [dict(m, doc=fx["doc_id"]) for m in r["misses"]]
    print(f"fixtures scored: {docs} (skipped, PDF not found: {skipped})\n")
    if not total:
        print("nothing to score: no fixture PDFs found")
        return
    print("| field | correct | checked | accuracy |\n|---|---:|---:|---:|")
    for k, (ok, n) in sorted(total.items()):
        print(f"| {k} | {ok} | {n} | {ok / n * 100 if n else 0:.1f}% |")
    ok = sum(v[0] for v in total.values())
    n = sum(v[1] for v in total.values())
    print(f"| **all** | {ok} | {n} | {ok / n * 100 if n else 0:.2f}% |")
    for m in misses:
        print(f"MISS {m['doc']} {m['where']} {m['field']}: expected {m['expected']!r} got {m['got']!r}")


if __name__ == "__main__":
    main()
