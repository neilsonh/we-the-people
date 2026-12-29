import io
import time
import unittest
import zipfile
from unittest import mock

from core.db import connect
from federal.disclosures import networth, trades
from house_disclosures import Filing, Holding, Row


def index(*rows):
    tags = ("Last", "First", "FilingType", "StateDst", "FilingDate", "DocID")
    body = "".join("<Member>" + "".join(f"<{t}>{v}</{t}>" for t, v in zip(tags, r)) + "</Member>" for r in rows)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr("2025FD.xml", f"<FinancialDisclosure>{body}</FinancialDisclosure>")
    return out.getvalue()


def holding(low, high, text="$", owner="self"):
    return Holding(owner, "Thing", "ST", None, low, high, text, [], None, None, "", 1)


def report(holdings, debts=(), **kw):
    rows = [Row("D", 1, cells) for cells in debts]
    kw = {"kind": "annual", "filing_year": 2025, "expected_rows": len(holdings)} | kw
    return Filing(holdings=list(holdings), schedules={"liabilities": rows}, **kw)


class NetWorthTests(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        for who in (
            ("A1", "Ann", "Able", "UT", 1),
            ("B1", "Nanette", "Barragán", "CA", 44),
            ("M1", "April", "McClain Delaney", "MD", 6),
            ("H1", "Ashley", "Hinson", "IA", 2),
        ):
            self.conn.execute(
                "INSERT INTO members (bioguide_id, first_name, last_name, full_name, state, district, chamber, in_office)"
                " VALUES (?, ?, ?, '', ?, ?, 'house', 1)",
                who,
            )
            self.conn.execute(
                "INSERT INTO terms (bioguide_id, chamber, start_date, end_date, state, district)"
                " VALUES (?, 'house', '2025-01-03', '2027-01-03', ?, ?)",
                (who[0], who[3], who[4]),
            )

    def add(self, doc, filed, filing, kind="O"):
        for f in networth.parse_index(index(("Able", "Ann", "O", "UT01", filed, doc)), 2025):
            networth.save_filing(self.conn, f)
        networth.save_report(self.conn, doc, *networth.read_report(filing, 2025))

    def status(self, doc):
        return self.conn.execute("SELECT status FROM annual_filings WHERE filing_id = ?", (doc,)).fetchone()[0]

    def test_house_job_never_opens_senate_reports(self):
        self.conn.execute(
            "INSERT INTO annual_filings (filing_id, report_year, report_type, status, source_url)"
            " VALUES ('s1', 2025, 'annual', 'listed', 'https://efdsearch.senate.gov/search/view/annual/s1/')"
        )
        asked = []

        def fetch(conn, source, url, **kw):
            asked.append(url)

        with mock.patch.object(networth, "fetch", fetch):
            result = networth.sync(self.conn, (), time.time() + 60, 10)
        self.assertEqual((asked, result["left"]), ([], 0))
        self.assertEqual(self.conn.execute("SELECT status FROM annual_filings").fetchone()[0], "listed")

    def test_index_keeps_members_reports_only(self):
        rows = networth.parse_index(
            index(
                ("Able", "Ann", "O", "UT01", "5/12/2026", "10000001"),
                ("Able", "Ann", "A", "UT01", "6/12/2026", "9100001"),
                ("Able", "Ann", "P", "UT01", "6/12/2026", "20000001"),
                ("Hopeful", "Al", "C", "UT01", "5/12/2026", "10000002"),
                ("Hopeful", "Al", "A", "UT01", "5/12/2026", "10000003"),
            ),
            2025,
        )
        self.assertEqual(
            [(r["filing_id"], r["report_type"], r["electronic"]) for r in rows],
            [("10000001", "annual", True), ("9100001", "amendment", False)],
        )

    def test_range_and_newest_filing(self):
        debt = {"Creditor": "Bank", "Type": "Mortgage", "Amount of Liability": "$100,001 - $250,000"}
        self.add("10000001", "5/12/2026", report([holding(1_001, 15_000)]))
        self.add(
            "10000002",
            "8/12/2026",
            report(
                [holding(1_000_001, 5_000_000), holding(50_000_001, None), holding(None, None, "Undetermined")], [debt]
            ),
        )
        rows = self.conn.execute("SELECT * FROM member_net_worth").fetchall()
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual((r["bioguide_id"], r["filing_id"]), ("A1", "10000002"))
        self.assertEqual(r["net_low"], 51_000_002 - 250_000)
        self.assertEqual(r["net_high"], 55_000_001 - 100_001)
        self.assertEqual((r["open_ended"], r["no_value"], r["debts_open_ended"]), (1, 1, 0))

    def test_children_are_left_out_of_net_worth(self):
        self.add("10000001", "5/12/2026", report([holding(1_001, 15_000), holding(100_001, 250_000)]))
        self.conn.execute("UPDATE annual_assets SET owner = 'dependent' WHERE value_min = 100001")
        self.conn.execute(
            "INSERT INTO annual_debts (filing_id, seq, owner, creditor, amount_min, amount_max)"
            " VALUES ('10000001', 90, 'dependent', 'Bank', 10001, 15000), ('10000001', 91, 'spouse', 'Bank', 100, 200)"
        )
        r = self.conn.execute("SELECT * FROM member_net_worth").fetchone()
        self.assertEqual((r["net_low"], r["net_high"]), (1_001 - 200, 15_000 - 100))
        self.assertEqual((r["assets"], r["debts"]), (1, 1))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM annual_assets").fetchone()[0], 2)

    def test_untrusted_totals_are_held_back(self):
        self.add("10000001", "5/12/2026", report([holding(1_001, 15_000)], expected_rows=2))
        self.add("10000002", "5/13/2026", report([holding(None, None, "$1,0?1")]))
        self.add("10000003", "5/14/2026", report([], [{"Creditor": "Bank"}]))
        self.assertEqual([self.status(f"1000000{i}") for i in (1, 2, 3)], ["review"] * 3)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM member_net_worth").fetchone()[0], 0)

    def test_debt_drawn_as_one_line(self):
        debt = {"Owner Creditor Type Amount": "Credit Union January 2024 Personal Loan $10,000 - $15,000"}
        _, debts, problems = networth.read_report(report([], [debt]), 2025)
        self.assertEqual((debts[0][4:6], problems), ((10_000, 15_000), []))

    def test_clerk_spellings_match_the_seat_holder(self):
        def match(first, last, sd):
            return trades.match_member(self.conn, {"first_name": first, "last_name": last, "state_district": sd})

        self.assertEqual(match("Nanette", "Barragan", "CA44"), "B1")
        self.assertEqual(match("April McClain", "Delaney", "MD06"), "M1")
        self.assertEqual(match("Ashley Hinson", "Arenholz", "IA02"), "H1")
        self.assertIsNone(match("Ashley", "Other", "IA02"))
        self.conn.execute("UPDATE members SET in_office = 0 WHERE bioguide_id = 'H1'")
        self.assertEqual(match("Ashley Hinson", "Arenholz", "IA02"), "H1")
        self.conn.execute("UPDATE members SET chamber = 'senate', district = NULL WHERE bioguide_id = 'H1'")
        self.assertEqual(match("Ashley Hinson", "Arenholz", "IA02"), "H1")


if __name__ == "__main__":
    unittest.main()
