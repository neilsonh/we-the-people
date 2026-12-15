import unittest
from pathlib import Path

from house_disclosures.golden import find_pdf, load_fixtures, score

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
SAMPLES = HERE.parent / "samples"


class Golden(unittest.TestCase):
    def test_fixtures(self):
        fixtures = load_fixtures(FIXTURES)
        self.assertGreater(len(fixtures), 0)
        for fx in fixtures:
            with self.subTest(doc=fx["doc_id"]):
                pdf = find_pdf(fx["doc_id"], FIXTURES, [SAMPLES])
                if pdf is None:
                    self.skipTest(f"{fx['doc_id']}.pdf not available locally")
                result = score(fx, pdf)
                self.assertEqual(result["misses"], [], f"{fx['doc_id']}: {result['misses'][:5]}")


if __name__ == "__main__":
    unittest.main()
