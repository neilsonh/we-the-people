import json
import os
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from core import fetch
from core.db import connect
from federal.disclosures import jobs, senate_trades
from federal.members import legislators

DATASET = (Path(__file__).resolve().parent / "fixtures" / "senate_ptrs.json").read_text()
TODAY = date(2025, 3, 5)


def person(bioguide, first, last, kind, state, start="2025-01-03", end="2031-01-03"):
    term = {"type": kind, "start": start, "end": end, "state": state, "party": "Democrat"}
    if kind == "rep":
        term["district"] = 1
    return {"id": {"bioguide": bioguide}, "name": {"first": first, "last": last}, "bio": {}, "terms": [term]}


class Case(unittest.TestCase):
    def setUp(self):
        self.calls = []
        real_request, real_wait = fetch.scraper.request, fetch.scraper.wait
        fetch.scraper.wait = lambda delay: None
        self.addCleanup(setattr, fetch.scraper, "request", real_request)
        self.addCleanup(setattr, fetch.scraper, "wait", real_wait)
        self.serve(200, DATASET)

    def serve(self, status, body):
        def request(url, body_=None, headers=None, **kw):
            self.calls.append(url)
            return status, body.encode()

        fetch.scraper.request = request

    def seeded(self):
        conn = connect(":memory:")
        self.addCleanup(conn.close)
        legislators.save_members(
            conn,
            json.dumps(
                [
                    person("S1", "Sue", "Sen", "sen", "MD"),
                    person("T1", "Tim", "Scott", "sen", "SC"),
                    person("R1", "Rick", "Scott", "sen", "FL"),
                    person("H1", "Sue", "Sen", "rep", "UT"),
                ]
            ),
        )
        return conn


class ParseTests(Case):
    def test_report_becomes_stock_trades_rows(self):
        filing, rows = senate_trades.parse_report(json.loads(DATASET)["reports"][0])
        self.assertEqual(
            (filing["filing_id"][:8], filing["kind"], filing["filing_date"]), ("aaaaaaaa", "ptr", "2025-02-14")
        )
        apple, msft, muni = rows
        self.assertEqual(
            (apple["ticker"], apple["owner"], apple["transaction_type"], apple["asset_type"]),
            ("AAPL", None, "sale_partial", "ST"),
        )
        self.assertEqual(
            (apple["amount_min"], apple["amount_max"], apple["notified_date"]), (50001, 100000, "2025-02-14")
        )
        self.assertEqual((msft["ticker"], msft["owner"], msft["transaction_type"]), ("MSFT", "SP", "purchase"))
        self.assertEqual((muni["asset"], muni["ticker"], muni["amount_max"]), ("PENNSYLVANIA ST GO", None, None))

    def test_senators_match_by_name_and_first_name_breaks_ties(self):
        conn = self.seeded()
        match = lambda first, last: senate_trades.match_senator(conn, {"first_name": first, "last_name": last})
        self.assertEqual(
            (match("Sue Q", "Sen"), match("Timothy E", "Scott"), match("Rick", "Scott"), match("Pat", "Nobody")),
            ("S1", "T1", "R1", None),
        )


class SyncTests(Case):
    def test_reports_are_stored_with_trades_and_paper_listed(self):
        conn = self.seeded()
        result = senate_trades.sync(conn, today=TODAY)
        self.assertEqual(
            {k: result[k] for k in ("new_reports", "paper", "trades", "unmatched_senators")},
            {"new_reports": 3, "paper": 1, "trades": 4, "unmatched_senators": 1},
        )
        self.assertNotIn("warning", result)
        rows = {
            r["filing_id"][:8]: (r["chamber"], r["status"], r["bioguide_id"], r["trades"], r["state_district"])
            for r in conn.execute("SELECT * FROM ptr_filings")
        }
        self.assertEqual(
            rows,
            {
                "aaaaaaaa": ("senate", "parsed", "S1", 3, "MD"),
                "bbbbbbbb": ("senate", "paper", "T1", None, "SC"),
                "cccccccc": ("senate", "parsed", None, 1, None),
            },
        )
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM stock_trades WHERE bioguide_id='S1'").fetchone()[0], 3)

    def test_second_run_adds_nothing(self):
        conn = self.seeded()
        senate_trades.sync(conn, today=TODAY)
        again = senate_trades.sync(conn, today=TODAY)
        self.assertEqual((again["new_reports"], again["trades"]), (0, 0))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM stock_trades").fetchone()[0], 4)
        self.assertEqual(len(self.calls), 2)

    def test_stale_dataset_is_flagged(self):
        result = senate_trades.sync(self.seeded(), today=date(2025, 3, 20))
        self.assertEqual(result["warning"], "senate-ptr not updated for 16 days")

    def test_trades_job_keeps_house_result_when_senate_is_blocked(self):
        conn = self.seeded()
        real_house = jobs.sync_trades
        jobs.sync_trades = lambda *a, **k: {"parsed": 1}
        self.addCleanup(setattr, jobs, "sync_trades", real_house)
        real_backup = jobs.senate_backup
        jobs.senate_backup = lambda *a, **k: {"blocked": "backup not tried in tests"}
        self.addCleanup(setattr, jobs, "senate_backup", real_backup)
        self.serve(403, "nope")
        result = jobs.trades_job(conn, time.time() + 30, 5)
        self.assertEqual(result["house"], {"parsed": 1})
        self.assertIn("blocked", result["senate"])

    def test_the_quick_update_never_opens_the_backup(self):
        conn = self.seeded()
        years = []
        real_house, real_backup = jobs.sync_trades, jobs.senate_backup
        jobs.sync_trades = lambda conn, wanted, *a: years.append(wanted) or {"parsed": 1}
        jobs.senate_backup = lambda *a, **k: self.fail("opened the backup")
        self.addCleanup(setattr, jobs, "sync_trades", real_house)
        self.addCleanup(setattr, jobs, "senate_backup", real_backup)
        result = jobs.latest_trades_job(conn, time.time() + 30, 5)
        self.assertEqual(
            (years, result["house"], result["senate"]["trades"]), ([(date.today().year,)], {"parsed": 1}, 4)
        )


if __name__ == "__main__":
    unittest.main()
