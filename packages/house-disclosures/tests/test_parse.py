import io
import json
import unittest
from pathlib import Path
from unittest import mock

from pypdf import PageObject

from house_disclosures import parse
from house_disclosures.check import check_filing
from house_disclosures.cli import main
from house_disclosures.models import Filing
from house_disclosures.ptr import _Row, _trade

PDFS = Path(__file__).resolve().parent / "fixtures" / "pdfs"


class Parse(unittest.TestCase):
    def test_inputs_path_bytes_file(self):
        path = PDFS / "20034099.pdf"
        a = parse(path).to_dict()
        b = parse(path.read_bytes()).to_dict()
        with open(path, "rb") as fh:
            c = parse(fh).to_dict()
        self.assertEqual(a, b)
        self.assertEqual(a, c)
        json.dumps(a)

    def test_ptr_header_and_rows(self):
        f = parse(PDFS / "20034099.pdf")
        self.assertEqual(
            (f.kind, f.filing_id, f.state_district, f.filing_date), ("ptr", "20034099", "TX18", "2026-06-01")
        )
        self.assertEqual(len(f.trades), 7)
        self.assertEqual(f.expected_rows, 7)
        t = f.trades[3]
        self.assertEqual(
            (t.owner, t.ticker, t.transaction_type, t.amount_min, t.amount_max),
            ("spouse", "PINS", "sale", 15001, 50000),
        )
        self.assertEqual(f.trades[4].asset, "Pinterest, Inc. Class A Common Stock (PINS)")
        self.assertIn("trade date after filing date", f.trades[4].warnings)

    def test_row_split_across_pages(self):
        f = parse(PDFS / "20033725.pdf")
        tem = [t for t in f.trades if t.ticker == "TEM" and t.page == 2]
        self.assertTrue(tem)
        vsnt = next(t for t in f.trades if t.ticker == "VSNT")
        self.assertEqual((vsnt.amount_min, vsnt.amount_max, vsnt.transaction_type), (15, 15, "exchange"))
        self.assertTrue(any("exact figure" in w for w in vsnt.warnings))

    def test_annual(self):
        f = parse(PDFS / "10051528.pdf")
        self.assertEqual((f.kind, f.filing_type, f.filing_year), ("annual", "Annual Report", 2022))
        self.assertEqual(len(f.holdings), 6)
        rental = f.holdings[3]
        self.assertEqual(
            (rental.asset, rental.asset_type, rental.value_min, rental.value_max),
            ("Rental Property", "RP", 250001, 500000),
        )
        self.assertEqual(rental.location, "Knoxville, TN, US")
        self.assertEqual(f.schedules["liabilities"][0].cells["Amount of Liability"], "$500,001 - $1,000,000")

    def test_subholding_arrow(self):
        f = parse(PDFS / "10051603.pdf")
        h = f.holdings[1]
        self.assertEqual(h.subholding_of, "INDIANA 529")
        self.assertTrue(h.asset.startswith("College Choice 529"))

    def test_garbage(self):
        f = parse(b"not a pdf")
        self.assertEqual(f.kind, "unknown")
        self.assertTrue(f.warnings)

    def test_unreadable_page_is_reported(self):
        path = PDFS / "20033725.pdf"
        real = PageObject.extract_text
        calls = []

        def flaky(page, *args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise ValueError("broken content stream")
            return real(page, *args, **kwargs)

        with mock.patch.object(PageObject, "extract_text", flaky):
            f = parse(path)
        self.assertGreaterEqual(f.pages, 2)
        self.assertIn("page 2 unreadable: ValueError: broken content stream", f.warnings)
        self.assertFalse(any("unreadable" in w for w in parse(path).warnings))

    def _row(self, owner="", cap=""):
        r = _Row(1)
        for k, v in {
            "owner": owner,
            "asset": "Apple Inc. (AAPL) [ST]",
            "tx": "P",
            "date": "01/02/2024",
            "notified": "01/03/2024",
            "amount": "$1,001 - $15,000",
            "cap": cap,
        }.items():
            if v:
                r.parts[k].append(v)
        return r

    def test_unknown_owner_is_none(self):
        filing = Filing(kind="ptr", filing_date="2024-01-10")
        t = _trade(self._row(owner="XX"), filing)
        self.assertIsNone(t.owner)
        self.assertIn("unknown owner code 'XX'", t.warnings)
        self.assertEqual(_trade(self._row(owner="SP"), filing).owner, "spouse")
        self.assertEqual(_trade(self._row(), filing).owner, "self")
        filing.trades, filing.expected_rows = [t], 1
        self.assertEqual(check_filing(filing)["owners"], ["row 1 (p1): owner None"])

    def test_cap_gains_cell(self):
        filing = Filing(kind="ptr", filing_date="2024-01-10")
        self.assertIsNone(_trade(self._row(), filing).cap_gains_over_200)
        self.assertTrue(_trade(self._row(cap="Yes"), filing).cap_gains_over_200)
        self.assertFalse(_trade(self._row(cap="No"), filing).cap_gains_over_200)
        odd = _trade(self._row(cap="maybe"), filing)
        self.assertIsNone(odd.cap_gains_over_200)
        self.assertIn("unrecognised capital-gains cell: 'maybe'", odd.warnings)

    def test_fixture_pdfs_pass_invariants(self):
        for pdf in sorted(PDFS.glob("*.pdf")):
            with self.subTest(pdf=pdf.name):
                f = parse(pdf)
                if f.kind == "paper":
                    continue
                problems = {k: v for k, v in check_filing(f).items() if v}
                self.assertEqual(problems, {})


class Cli(unittest.TestCase):
    def test_parse_command(self):
        import contextlib

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["parse", str(PDFS / "20016861.pdf"), "--compact"]), 0)
        self.assertEqual(json.loads(out.getvalue())["filing_id"], "20016861")


if __name__ == "__main__":
    unittest.main()
