import shutil
import unittest
from pathlib import Path

from house_disclosures import parse

PDF = Path(__file__).resolve().parent / "fixtures" / "pdfs" / "8220747.pdf"


class Paper(unittest.TestCase):
    def test_detected_without_ocr(self):
        f = parse(PDF)
        self.assertEqual(f.kind, "paper")
        self.assertTrue(f.needs_review)
        self.assertEqual(f.trades, [])

    @unittest.skipUnless(shutil.which("tesseract"), "tesseract not installed")
    def test_ocr_preview(self):
        try:
            import pypdfium2  # noqa: F401
        except ImportError:
            self.skipTest("pypdfium2 not installed")
        f = parse(PDF, ocr=True)
        self.assertTrue(f.needs_review)
        self.assertEqual(f.ocr["header"]["name"]["value"], "Gus Bilirakis")
        tickers = [r["ticker"]["value"] for r in f.ocr["candidate_rows"] if r["ticker"]]
        self.assertIn("GEV", tickers)
        for r in f.ocr["candidate_rows"]:
            self.assertTrue(r["needs_review"])
            self.assertTrue(0 <= r["line_confidence"] <= 1)


if __name__ == "__main__":
    unittest.main()
