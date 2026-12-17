import os
import tempfile
import unittest

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from core.db import connect
from federal.disclosures import amendments, trades
from health import checks


def row(name, day="2026-03-02", kind="purchase", low=1001, owner=None, change=None):
    return {
        "owner": owner,
        "asset": f"{name} Inc",
        "asset_type": "ST",
        "ticker": name,
        "transaction_type": kind,
        "trade_date": day,
        "notified_date": None,
        "amount_min": low,
        "amount_max": low + 1000,
        "change": change,
    }


class Case(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        self.addCleanup(self.conn.close)

    def file(self, filing_id, rows, filed, chamber="house", title=None, who="A1"):
        self.conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, chamber, bioguide_id, filing_date, title, source_url)"
            " VALUES (?, 2026, ?, ?, ?, ?, 'u')",
            (filing_id, chamber, who, filed, title),
        )
        trades.save_trades(self.conn, filing_id, rows)

    def current(self):
        amendments.update(self.conn)
        self.assertEqual(amendments.update(self.conn), amendments.update(self.conn))
        return [tuple(r) for r in self.conn.execute("SELECT filing_id, ticker FROM current_trades ORDER BY 1, seq")]


class ReportingTimeTests(Case):
    def days(self):
        amendments.update(self.conn)
        return [tuple(r) for r in self.conn.execute("SELECT filing_id, days_to_report FROM trade_reports ORDER BY 1")]

    def test_days_run_to_the_filing_and_not_the_notice(self):
        self.file("a", [row("X", day="2026-03-02") | {"notified_date": "2026-03-05"}], "2026-04-30")
        self.assertEqual(self.days(), [("a", 59)])

    def test_a_corrected_trade_keeps_its_first_filing_date(self):
        title = "Periodic Transaction Report for 03/20/2026"
        for filing_id, filed, amendment in (
            ("a", "2026-03-20", ""),
            ("b", "2026-06-01", " (Amendment 1)"),
            ("c", "2026-08-01", " (Amendment 2)"),
        ):
            self.file(filing_id, [row("X", day="2026-03-02")], filed, "senate", title + amendment)
        self.assertEqual(self.days(), [("c", 18)])


class SenateTests(Case):
    def report(self, filing_id, rows, amendment="", who="A1", day="04/10/2026"):
        title = f"Periodic Transaction Report for {day}{amendment}"
        self.file(filing_id, rows, "2026-04-10", "senate", title, who)

    def test_title(self):
        read = lambda end: amendments.version("Periodic Transaction Report" + end)
        self.assertEqual(read(" for 04/10/2026"), ("04/10/2026", 0))
        self.assertEqual(read(" for 04/10/2026 (Amendment 12)"), ("04/10/2026", 12))
        self.assertEqual(read(" for 04/10/2026 (Amendment)"), ("04/10/2026", 1))
        self.assertIsNone(read(" (paper)"))
        self.assertIsNone(amendments.version(None))

    def test_the_newest_amendment_counts(self):
        self.report("a", [row("X"), row("Y")])
        self.report("b", [row("X"), row("Y", low=15001)], " (Amendment 1)")
        self.report("c", [row("X"), row("Y", low=50001)], " (Amendment 2)")
        self.assertEqual(self.current(), [("c", "X"), ("c", "Y")])

    def test_an_amendment_goes_with_the_report_it_repeats(self):
        self.report("a", [row("X"), row("Y")])
        self.report("b", [row("P", "2026-02-01"), row("Q", "2026-02-03")])
        self.report("c", [row("P", "2026-02-01"), row("Q", "2026-02-04")], " (Amendment 1)")
        self.report("d", [row("X"), row("Y")], who="B2")
        self.assertEqual([i for i, _ in self.current()], ["a", "a", "c", "c", "d", "d"])

    def test_an_amendment_titled_with_another_date_needs_the_same_rows(self):
        self.report("a", [row("X"), row("Y")])
        self.report("b", [row("X"), row("Y")], " (Amendment 1)", day="04/11/2026")
        self.report("c", [row("X", "2026-01-05"), row("Y", "2026-01-06")], " (Amendment 1)", day="02/01/2026")
        self.assertEqual([i for i, _ in self.current()], ["b", "b", "c", "c"])

    def test_two_reports_on_one_day_and_an_unrelated_amendment_all_count(self):
        self.report("a", [row("X")])
        self.report("b", [row("X")])
        self.report("c", [row("Z", "2026-01-05", "sale", 50001)], " (Amendment 1)")
        self.assertEqual([i for i, _ in self.current()], ["a", "b", "c"])


class CheckTests(Case):
    def test_good_data_passes_and_a_repeated_report_is_named(self):
        self.file("1", [row("X"), row("Y")], "2026-04-01")
        self.assertEqual(checks.failing(self.conn), [])
        self.file("2", [row("X"), row("Y")], "2026-05-01")
        self.assertEqual(checks.failing(self.conn), ["2 of 4 trades are counted in more than one report"])


class HouseTests(Case):
    def test_amended_and_deleted_rows_replace_only_the_trade_they_correct(self):
        self.file("1", [row("X"), row("Y"), row("Z")], "2026-04-01")
        self.file("2", [row("X", low=15001, change="Amended"), row("Y", change="Deleted")], "2026-05-01")
        self.assertEqual(self.current(), [("1", "Z"), ("2", "X")])

    def test_the_same_day_owner_and_amount_decide_between_look_alikes(self):
        self.file("1", [row("X", owner="SP"), row("X"), row("X", low=15001)], "2026-04-01")
        self.file("2", [row("X", low=15001, change="Deleted")], "2026-05-01")
        self.current()
        gone = [r[0] for r in self.conn.execute("SELECT seq FROM stock_trades WHERE replaced_by = '2'")]
        self.assertEqual(gone, [2])

    def test_a_corrected_date_is_matched_only_when_one_trade_fits(self):
        self.file("1", [row("X", "2026-02-02"), row("Y", "2026-03-05"), row("Y", "2026-03-06")], "2026-04-01")
        self.file("2", [row("X", change="Amended"), row("Y", change="Amended")], "2026-05-01")
        self.assertEqual(self.current(), [("1", "Y"), ("1", "Y"), ("2", "X"), ("2", "Y")])

    def test_other_members_later_reports_and_the_other_side_are_left_alone(self):
        self.file("1", [row("X", kind="sale")], "2026-04-01")
        self.file("2", [row("X")], "2026-04-01", who="B2")
        self.file("3", [row("X", change="Amended")], "2026-05-01")
        self.file("4", [row("X")], "2026-06-01")
        self.assertEqual([i for i, _ in self.current()], ["1", "2", "3", "4"])


if __name__ == "__main__":
    unittest.main()
