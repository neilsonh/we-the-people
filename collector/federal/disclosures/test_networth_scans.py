import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from core.db import connect
from federal.disclosures import networth, readers, scans
from federal.disclosures import networth_scans as ns


def asset(name, value, owner="", heading=False):
    return {"owner": owner, "asset": name, "heading": heading, "value": value, "income": "I"}


def debt(creditor, amount, owner=""):
    return {"owner": owner, "creditor": creditor, "incurred": "5/20", "type": "Mortgage", "amount": amount}


def page(kind, *rows, handwritten=False):
    return {"kind": kind, "turns": ["top"], "rows": list(rows), "handwritten": handwritten, "note": "", "cost": 0.001}


COVER = {"kind": "cover", "turns": ["top"], "cost": 0.0005}


class NetWorthScanTests(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        offline = mock.patch.object(scans, "fetch", side_effect=AssertionError("tried to use the network"))
        offline.start()
        self.addCleanup(offline.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        for target, value in (("DATA", self.data), ("CHECKED_FILE", self.data / "c.json"), ("setting", lambda n: None)):
            patch = mock.patch.object(ns, target, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.check({})
        self.others = ()

    def check(self, entries):
        (self.data / "c.json").write_text(json.dumps(entries))

    def filing(self, filing_id, *pages, year=2025, kind="annual", filed="2026-05-15", status="paper", url=None):
        url = url or f"https://disclosures-clerk.house.gov/public_disc/financial-pdfs/{year}/{filing_id}.pdf"
        self.conn.execute(
            "INSERT INTO annual_filings (filing_id, report_year, report_type, bioguide_id, filing_date, status, source_url)"
            " VALUES (?, ?, ?, 'K1', ?, ?, ?)",
            (filing_id, year, kind, filed, status, url),
        )
        if pages:
            folder = self.data / "raw" / "annual" / str(year)
            folder.mkdir(parents=True, exist_ok=True)
            for n in range(2):
                self.reading(filing_id, n, *(self.others if n and self.others else pages), year=year)

    def reading(self, filing_id, n, *pages, year=2025):
        path = self.data / "raw" / "annual" / str(year) / f"{filing_id}.scan{n + 1 if n else ''}.json"
        path.write_text(json.dumps({"filing_id": filing_id, "model": "m", "pages": list(pages)}))

    def sync(self):
        return ns.sync(self.conn, time.time() + 60, 10)

    def test_senate_paper_reports_are_left_alone(self):
        self.filing("s1", url="https://efdsearch.senate.gov/search/view/paper/s1/")
        ns.setting = lambda name: "key"
        with mock.patch.object(readers, "gather", side_effect=AssertionError("tried to read a Senate scan")):
            self.assertNotIn("failed", self.sync())
        self.assertEqual(self.status("s1")[0], "paper")

    def test_unreadable_scan_is_noted_and_skipped(self):
        self.filing("9001")
        ns.setting = lambda name: "key"
        with mock.patch.object(readers, "gather", side_effect=IOError("openrouter: answer is not JSON")):
            self.assertEqual(self.sync()["failed"], 1)
        self.assertEqual(self.status("9001")[0], "paper")
        self.assertIn("not JSON", self.status("9001")[2])

    def status(self, filing_id):
        sql = "SELECT status, read_by, error FROM annual_filings WHERE filing_id = ?"
        return tuple(self.conn.execute(sql, (filing_id,)).fetchone())

    def worth(self):
        sql = "SELECT report_year, filing_id, assets, net_low, net_high FROM member_net_worth ORDER BY 1"
        return [tuple(r) for r in self.conn.execute(sql)]

    def test_column_letters(self):
        self.assertEqual(ns.VALUES["B"], (1, 1000, "$1 - $1,000"))
        self.assertEqual(ns.VALUES["H"], (500001, 1000000, "$500,001 - $1,000,000"))
        self.assertEqual(ns.VALUES["M"], (1000001, None, "Spouse/DC Over $1,000,000"))
        self.assertEqual(ns.AMOUNTS["A"], (10001, 15000, "$10,001 - $15,000"))
        self.assertEqual(ns.AMOUNTS["D"], (100001, 250000, "$100,001 - $250,000"))
        self.assertEqual(ns.AMOUNTS["J"], (50000001, None, "Over $50,000,000"))

    def test_typed_report_counts_without_a_person(self):
        rows = [asset("Trust", "", "SP", heading=True), asset("Fund (VFINX)", "D"), asset("Pension", "U", "JT")]
        self.filing("1", COVER, page("assets", *rows), page("debts", debt("Bank", "A")))
        self.assertEqual(self.sync()["read"], 1)
        self.assertEqual(self.status("1"), ("parsed", "m + m", None))
        self.assertEqual(self.worth(), [(2025, "1", 2, 1, 39999)])
        saved = self.conn.execute("SELECT owner, asset, ticker, account, value_text FROM annual_assets ORDER BY seq")
        self.assertEqual(
            [tuple(r) for r in saved],
            [
                ("spouse", "Fund (VFINX)", "VFINX", "Trust", "$15,001 - $50,000"),
                ("joint", "Pension", None, "Trust", "Undetermined"),
            ],
        )

    def test_doubtful_reports_wait_for_a_person(self):
        good = page("assets", asset("Fund", "D"))
        self.filing("hand", page("assets", asset("Fund", "D"), handwritten=True))
        self.filing("unread", page("assets", asset("Fund", "D"), asset("Farm", "?")))
        self.filing("blank", page("assets", asset("Farm", "")))
        self.filing("attached", good, {"kind": "statement", "turns": ["top"], "cost": 0})
        self.filing("empty", COVER)
        self.filing("amended", good, kind="amendment")
        self.assertEqual(self.sync()["review"], 6)
        self.assertEqual(self.worth(), [])
        self.assertEqual(self.status("unread")[2], "page 1: can't read 'Farm'")

    def test_readers_that_disagree_on_a_value_hold_the_report_until_a_third_settles_it(self):
        self.others = (page("assets", asset("Fund", "G")),)
        self.filing("1", page("assets", asset("Fund", "D")))
        self.assertEqual(self.sync()["left"], 1)
        self.reading("1", 2, page("assets", asset("FUND.", "G")))
        self.assertEqual(self.sync()["read"], 1)
        self.assertEqual(self.worth(), [(2025, "1", 1, 250001, 500000)])

    def test_three_different_readings_wait_for_a_person(self):
        self.others = (page("assets", asset("Fund", "G")),)
        self.filing("1", page("assets", asset("Fund", "D")))
        self.reading("1", 2, page("assets", asset("Fund", "H")))
        self.assertEqual(self.sync()["review"], 1)
        self.assertEqual(self.worth(), [])

    def test_fixes_release_a_reading(self):
        self.filing("1", page("assets", asset("Fund", "D"), asset("Farm", "?"), asset("N/A", ""), handwritten=True))
        self.sync()
        self.assertEqual(self.status("1")[0], "review")
        self.check(
            {"1": {"fix": [{"page": 1, "asset": "Farm", "value": "E"}, {"page": 1, "asset": "N/A", "skip": True}]}}
        )
        self.sync()
        self.assertEqual(self.status("1"), ("parsed", "checked", None))
        self.assertEqual(self.worth(), [(2025, "1", 2, 65002, 150000)])

    def test_a_fix_that_matches_nothing_is_a_problem(self):
        self.filing("1", page("assets", asset("Fund", "D")))
        self.check({"1": {"fix": [{"page": 1, "asset": "Fond", "value": "E"}]}})
        self.sync()
        self.assertEqual(self.status("1")[0], "review")

    def test_checked_rows_replace_the_reading(self):
        self.filing("1")
        self.check(
            {"1": {"assets": [["", "Brokerage", "$92,044"]], "debts": [["JT", "Bank", "Mortgage", "5/20", "A"]]}}
        )
        self.sync()
        self.assertEqual(self.worth(), [(2025, "1", 1, 92044 - 15000, 92044 - 10001)])

    def test_amendment_letter_is_added_to_the_report_it_amends(self):
        self.filing("2", filed="2026-06-16", kind="amendment")
        self.filing("1", year=2024, filed="2025-05-15", status="listed")
        self.check({"2": {"year": 2024, "base": "1", "drop": ["self: Old"], "assets": [["SP", "New fund", "D"]]}})
        self.assertEqual(self.sync()["left"], 1)
        rows = [ns.asset_row("", "Old fund", "C"), ns.asset_row("", "Cash", "B")]
        networth.save_report(self.conn, "1", rows, [ns.debt_row("", "Bank", "Loan", "5/20", "A")], [])
        self.sync()
        self.assertEqual(self.worth(), [(2024, "2", 2, 15002 - 15000, 51000 - 10001)])

    def test_partial_amendment_leaves_the_report_alone(self):
        self.filing("1", page("assets", asset("Fund", "D")))
        self.filing("2", filed="2026-06-16", kind="amendment")
        self.check({"2": {"partial": "adds a trip only"}})
        self.sync()
        self.assertEqual(self.status("2"), ("partial", "checked", "adds a trip only"))
        self.assertEqual([r[1] for r in self.worth()], ["1"])

    def test_long_reports_take_several_runs(self):
        self.filing("1", COVER, None)
        self.assertEqual(self.sync(), {"left": 1, "pages": 0, "cost": 0.0})
        self.assertEqual(self.status("1")[0], "paper")

    def test_checked_file_is_valid(self):
        entries = json.loads((Path(ns.__file__).parent / "networth_checked.json").read_text())
        for entry in entries.values():
            for row in entry.get("assets", ()):
                ns.asset_row(*row)
            for row in entry.get("debts", ()):
                ns.debt_row(*row)
            self.assertTrue(entry.keys() <= {"assets", "debts", "base", "drop", "year", "fix", "partial", "review"})


if __name__ == "__main__":
    unittest.main()
