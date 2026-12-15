import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())
os.environ.pop("CONGRESS_API_KEY", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disclosures import jobs, trades
from house_disclosures import Filing, Trade
from testing import Case

PDFS = Path(__file__).resolve().parents[2] / "packages" / "house-disclosures" / "tests" / "fixtures" / "pdfs"


def trade(**kw):
    row = {
        "owner": None,
        "asset": "Acme Corp (ACME)",
        "asset_type": "ST",
        "ticker": "ACME",
        "transaction_type": "purchase",
        "trade_date": "2026-03-02",
        "notified_date": "2026-03-10",
        "amount_min": 1001,
        "amount_max": 15000,
    }
    return {**row, **kw}


class TradeTests(Case):
    def test_a_report_becomes_rows_with_our_codes(self):
        filing = Filing(
            kind="ptr",
            expected_rows=3,
            trades=[
                Trade(
                    "spouse", "Acme Corp (ACME)", "ST", "ACME", "sale", "2026-03-02", "2026-03-10", 1001, 15000, "", 1
                ),
                Trade(
                    "self", "Litecoin (LTC)", "CT", "LTC", "purchase", "2026-03-02", None, 1001, 15000, "", 1, "Amended"
                ),
            ],
        )
        rows, problem = trades.from_filing(filing)
        self.assertEqual(
            [(r["owner"], r["ticker"], r["change"]) for r in rows], [("SP", "ACME", None), (None, None, "Amended")]
        )
        self.assertEqual(problem, "read 2 of 3 rows")
        with self.assertRaises(ValueError):
            trades.from_filing(Filing(kind="annual"))

    def test_impossible_dates_are_left_blank_and_noted(self):
        conn = self.seeded()
        conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, filing_date, source_url) VALUES ('1', 2026, '2026-03-31', 'u')"
        )
        rows = [
            trade(),
            trade(trade_date="2026-04-02"),
            trade(trade_date="2016-03-02"),
            trade(notified_date="2026-03-01"),
            trade(notified_date="2026-04-01"),
        ]
        trades.save_trades(conn, "1", rows)
        got = [tuple(r) for r in conn.execute("SELECT trade_date, notified_date FROM stock_trades ORDER BY seq")]
        ok, told = "2026-03-02", "2026-03-10"
        self.assertEqual(got, [(ok, told), (None, told), (None, told), (ok, None), (ok, None)])
        self.assertEqual(conn.execute("SELECT error FROM ptr_filings").fetchone()[0], "4 impossible dates left blank")

    def listed(self, conn, filing_id, year=2026, status="listed"):
        conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, filing_date, status, source_url) VALUES (?, ?, '2026-12-01', ?, 'u')",
            (filing_id, year, status),
        )

    def test_reports_are_read_once_and_again_from_disk_when_the_parser_changes(self):
        conn, asked = self.seeded(), []
        self.listed(conn, "20034528")
        self.listed(conn, "8220747")

        def get(conn, source, url, **k):
            if url.endswith("FD.zip"):
                return None
            asked.append(url)
            return (PDFS / f"{'20034528' if len(asked) == 1 else '8220747'}.pdf").read_bytes()

        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        self.addCleanup(setattr, trades, "PARSER", trades.PARSER)
        jobs.fetch = get
        counts = lambda: {k: v for k, v in jobs.sync_trades(conn, (2026,), time.time() + 60).items() if v}
        self.assertEqual(counts(), {"parsed": 1, "paper": 1})
        self.assertEqual(counts(), {})
        first = [tuple(r) for r in conn.execute("SELECT * FROM stock_trades")]
        conn.execute("UPDATE stock_trades SET asset = 'garbled'")
        trades.PARSER += 1
        self.assertEqual(counts(), {"parsed": 1})
        self.assertEqual([tuple(r) for r in conn.execute("SELECT * FROM stock_trades")], first)
        self.assertEqual(len(asked), 2)

    def test_index_keeps_ptrs_and_matches_members(self):
        import io
        import zipfile

        xml = (
            "<FinancialDisclosure><Member><Last>Able</Last><First>Ann</First><FilingType>P</FilingType>"
            "<StateDst>UT01</StateDst><FilingDate>3/31/2026</FilingDate><DocID>20034201</DocID></Member>"
            "<Member><Last>Able</Last><First>Ann</First><FilingType>A</FilingType><StateDst>UT01</StateDst>"
            "<FilingDate>3/31/2026</FilingDate><DocID>1</DocID></Member>"
            "<Member><Last>Cole</Last><First>Cy</First><FilingType>P</FilingType><StateDst>UT01</StateDst>"
            "<FilingDate>1/2/2026</FilingDate><DocID>8221</DocID></Member></FinancialDisclosure>"
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("2026FD.xml", xml)
        filings = trades.parse_index(buf.getvalue(), 2026)
        self.assertEqual(
            [(f["filing_id"], f["filing_date"], f["electronic"]) for f in filings],
            [("20034201", "2026-03-31", True), ("8221", "2026-01-02", False)],
        )
        conn = self.seeded()
        for f in filings:
            trades.save_filing(conn, f)
        rows = [
            trade(trade_date="2026-01-02"),
            trade(transaction_type="sale_partial"),
            trade(notified_date="2026-03-03"),
        ]
        trades.save_trades(conn, "20034201", rows)
        rows = conn.execute("SELECT filing_id, bioguide_id, status, trades FROM ptr_filings ORDER BY 1").fetchall()
        self.assertEqual([tuple(r) for r in rows], [("20034201", "A1", "parsed", 3), ("8221", "C1", "paper", None)])
        stats = conn.execute("SELECT * FROM member_trade_stats").fetchone()
        self.assertEqual((stats["trades"], stats["purchases"], stats["sales"], stats["reported_late"]), (3, 2, 1, 1))


class UnreadableReportTests(Case):
    def test_unreadable_ptr_records_the_error(self):
        conn = self.seeded()
        conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, status, source_url) VALUES ('2001', 2026, 'listed', 'u')"
        )
        real = jobs.fetch
        jobs.fetch = lambda conn, source, url, **k: None if url.endswith("FD.zip") else b"%PDF-1.7 not really"
        self.addCleanup(setattr, jobs, "fetch", real)
        result = jobs.sync_trades(conn, (2026,), time.time() + 30)
        self.assertEqual(result["failed"], 1)
        status, error = conn.execute("SELECT status, error FROM ptr_filings").fetchone()
        self.assertEqual(status, "failed")
        self.assertRegex(error, r"^\w+(Error|Exception)\b.*: ")


if __name__ == "__main__":
    unittest.main()
