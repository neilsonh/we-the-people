import json
import os
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import fetch
from core.db import connect
from disclosures import jobs, senate_efd
from members import legislators

FIXTURES = Path(__file__).resolve().parent / "fixtures"
PTR = (FIXTURES / "efd_ptr.html").read_text()
ANNUAL = (FIXTURES / "efd_annual.html").read_text()
AGREEMENT = '<form id="agreement_form"><input id="agree_statement" type="checkbox"></form>'
SEARCH_PAGE = '<input name="csrfmiddlewaretoken" value="tok">'
PTR_ID = "5bd12135-e879-4644-b658-8b2732c1ea80"
ANNUAL_ID = "d2e119c8-6f3a-46f5-9212-9d9b8d6b4734"


def row(first, last, kind, filing_id, title, filed):
    link = f'<a href="/search/view/{kind}/{filing_id}/" target="_blank">{title}</a>'
    return [first, last, f"{last}, {first} (Senator)", link, filed]


PTR_ROWS = [row("Rick", "Scott", "ptr", PTR_ID, "Periodic Transaction Report for 12/09/2026", "12/09/2026")]
ANNUAL_ROWS = [
    row("Roger F", "Wicker", "annual", ANNUAL_ID, "Annual Report for CY 2025 (Amendment 1)", "06/04/2026"),
    row("Sue", "Sen", "paper", "6c428e1e-58f3-4ef3-9ede-2b279f2752a7", "Annual Report", "05/18/2026"),
]


def person(bioguide, first, last, state):
    term = {"type": "sen", "start": "2025-01-03", "end": "2031-01-03", "state": state, "party": "Republican"}
    return {"id": {"bioguide": bioguide}, "name": {"first": first, "last": last}, "bio": {}, "terms": [term]}


class Response:
    def __init__(self, status):
        self.status = status


class Box:
    def __init__(self, page):
        self.page = page

    def count(self):
        return int("agree_statement" in self.page.html)

    def check(self):
        self.page.agreed = True
        self.page.url, self.page.html = senate_efd.BASE + "/search/", SEARCH_PAGE


class FakeEfd:
    def __init__(self, pages, challenge=False):
        self.pages, self.challenge = pages, challenge
        self.agreed, self.searches, self.opened = False, [], []
        self.url, self.html = senate_efd.HOME, AGREEMENT

    def content(self):
        return "Powered and protected by Akamai" if self.challenge else self.html

    def locator(self, selector):
        return Box(self)

    def wait_for_url(self, pattern, timeout):
        pass

    def wait_for_load_state(self, state):
        pass

    def goto(self, url, wait_until):
        self.opened.append(url)
        self.url = url
        if url == senate_efd.HOME:
            self.html = SEARCH_PAGE if self.agreed else AGREEMENT
        else:
            self.html = self.pages.get(url, "missing") if self.agreed else AGREEMENT
        return Response(200 if self.html != "missing" else 404)

    def evaluate(self, script, arg=None):
        if arg is None:
            return "tok" if self.agreed else None
        token, form = arg
        self.searches.append(form)
        rows = PTR_ROWS if form["report_types"] == senate_efd.PTR_REPORTS else ANNUAL_ROWS
        if form["start"] != "0":
            rows = []
        return 200, json.dumps({"data": rows, "recordsFiltered": len(rows)})


class Case(unittest.TestCase):
    def setUp(self):
        real_wait, real_setting = fetch.scraper.wait, senate_efd.setting
        fetch.scraper.wait = lambda delay: None
        senate_efd.setting = lambda name: "1"
        self.addCleanup(setattr, fetch.scraper, "wait", real_wait)
        self.addCleanup(setattr, senate_efd, "setting", real_setting)
        self.conn = connect(":memory:")
        self.addCleanup(self.conn.close)
        legislators.save_members(
            self.conn,
            json.dumps([person("S000148", "Rick", "Scott", "FL"), person("W000437", "Roger", "Wicker", "MS")]),
        )

    def site(self, **kw):
        self.page = FakeEfd(
            {
                senate_efd.BASE + f"/search/view/ptr/{PTR_ID}/": PTR,
                senate_efd.BASE + f"/search/view/annual/{ANNUAL_ID}/": ANNUAL,
            },
            **kw,
        )

        def browse(url, action, profile, timeout):
            self.assertEqual(profile, "senate-efd")
            return action(self.page)

        return browse

    def sync(self, **kw):
        return senate_efd.sync(
            self.conn, time.time() + 30, today=date(2026, 12, 12), delay=(0, 0), browse=self.site(), **kw
        )


class ParseTests(Case):
    def test_trade_report_rows(self):
        rows = senate_efd.parse_ptr(PTR)
        self.assertEqual(len(rows), 7)
        self.assertEqual(
            (rows[0]["owner"], rows[0]["asset_type"], rows[0]["transaction_type"], rows[0]["trade_date"]),
            ("SP", "GS", "sale", "2026-11-13"),
        )
        self.assertEqual((rows[0]["amount_min"], rows[0]["amount_max"]), (250001, 500000))
        self.assertEqual(senate_efd.filed_date(PTR), "2026-12-09")

    def test_annual_report_assets_and_debts(self):
        assets, debts, problems = senate_efd.parse_annual(ANNUAL)
        self.assertEqual(problems, [])
        self.assertEqual(senate_efd.report_year(ANNUAL), 2025)
        self.assertEqual(len(debts), 3)
        self.assertEqual(debts[0][:4], ("joint", "NewRez Ft. Washington, PA", "Mortgage", "2021"))
        held = next(a for a in assets if a[1].startswith("PGRWX"))
        self.assertEqual(held[:5], ("self", held[1], "MF", "PGRWX", "Putnam Investments IRA"))
        self.assertEqual(held[5:7], (50001, 100000))

    def test_accents_do_not_break_the_senator_match(self):
        legislators.save_members(self.conn, json.dumps([person("L000570", "Ben Ray", "Luján", "NM")]))
        found = senate_efd.match_senator(self.conn, {"first_name": "Ben Ray", "last_name": "Lujan", "filer": ""})
        self.assertEqual(found, "L000570")

    def test_changed_table_is_an_error_not_silence(self):
        with self.assertRaises(ValueError):
            senate_efd.parse_ptr("<table><tr><th>Date</th><th>What</th></tr><tr><td>1</td><td>2</td></tr></table>")


class SyncTests(Case):
    def test_off_until_the_agreement_setting_is_on(self):
        senate_efd.setting = lambda name: None
        self.assertIn("skipped", senate_efd.sync(self.conn, time.time() + 30, browse=self.never))

    def never(self, *a, **kw):
        raise AssertionError("eFD contacted")

    def test_accepts_the_agreement_then_reads_trades(self):
        result = self.sync()
        self.assertTrue(self.page.agreed)
        self.assertEqual(result["trades"]["parsed"], 1)
        filing = self.conn.execute(
            "SELECT bioguide_id, status FROM ptr_filings WHERE filing_id=?", (PTR_ID,)
        ).fetchone()
        self.assertEqual(tuple(filing), ("S000148", "parsed"))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM stock_trades").fetchone()[0], 7)

    def test_picks_up_from_the_newest_known_filing(self):
        self.conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, chamber, filing_date, status, source_url)"
            " VALUES ('old', 2026, 'senate', '2026-12-01', 'parsed', 'u')"
        )
        self.sync()
        self.assertEqual(self.page.searches[0]["submitted_start_date"], "11/28/2026 00:00:00")

    def test_annual_reports_land_with_the_house_ones(self):
        result = self.sync(ptrs=False, annual_years=(2025,))
        self.assertEqual(result["annual"], {"listed": 2, "parsed": 1, "review": 0})
        rows = self.conn.execute(
            "SELECT report_type, status, bioguide_id FROM annual_filings ORDER BY status"
        ).fetchall()
        self.assertEqual([tuple(r) for r in rows], [("annual", "paper", None), ("amendment", "parsed", "W000437")])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM annual_debts").fetchone()[0], 3)

    def test_akamai_page_pauses_the_site(self):
        browse = self.site(challenge=True)
        with self.assertRaises(fetch.Blocked):
            senate_efd.sync(self.conn, time.time() + 30, delay=(0, 0), browse=browse)
        self.assertIsNotNone(fetch.paused_until(self.conn, senate_efd.SOURCE))


class BackupTests(Case):
    def test_stale_github_dataset_switches_to_efd(self):
        calls = []
        real = (jobs.senate_trades.sync, jobs.senate_efd.sync, jobs.sync_trades, jobs.amendments.update)
        self.addCleanup(lambda: setattr_all(real))
        jobs.sync_trades = lambda *a: {"house": "ok"}
        jobs.amendments.update = lambda conn: 0
        jobs.senate_efd.sync = lambda conn, deadline, ptrs, budget: calls.append(ptrs) or {"trades": {}}
        jobs.senate_trades.sync = lambda conn: {"warning": "senate-ptr not updated for 5 days"}
        result = jobs.trades_job(self.conn, time.time() + 30, 10)
        self.assertEqual(calls, [True])
        self.assertIn("senate_backup", result)
        jobs.senate_trades.sync = lambda conn: {"new_reports": 2}
        self.assertNotIn("senate_backup", jobs.trades_job(self.conn, time.time() + 30, 10))
        self.assertEqual(calls, [True])


def setattr_all(real):
    jobs.senate_trades.sync, jobs.senate_efd.sync, jobs.sync_trades, jobs.amendments.update = real


if __name__ == "__main__":
    unittest.main()
