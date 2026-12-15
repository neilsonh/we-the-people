import sys

sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "src"))
from house_disclosures.layout import lines, open_pdf, page_spans

pages, failed = page_spans(open_pdf(sys.argv[1]))
for n, err in failed:
    print(f"page {n} unreadable: {err}", file=sys.stderr)
only = int(sys.argv[2]) if len(sys.argv) > 2 else None
for n, spans in enumerate(pages, 1):
    if only and n != only:
        continue
    print(f"===== page {n}")
    for line in lines(spans):
        print(
            f"{line[0].y:6.1f} "
            + "  ".join(
                f"[{s.x:.0f}{'b' if s.bold else ''}{'L' if s.small_caps else ''}{s.size:g}]{s.text}" for s in line
            )
        )
