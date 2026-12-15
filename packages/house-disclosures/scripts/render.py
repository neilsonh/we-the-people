import sys
from pathlib import Path

import pypdfium2 as pdfium

pdf, out = Path(sys.argv[1]), Path(sys.argv[2])
pages = {int(p) for p in sys.argv[3:]}
out.mkdir(parents=True, exist_ok=True)
doc = pdfium.PdfDocument(str(pdf))
for i, page in enumerate(doc, 1):
    if pages and i not in pages:
        continue
    page.render(scale=1.6).to_pil().save(out / f"{pdf.stem}-p{i}.png")
