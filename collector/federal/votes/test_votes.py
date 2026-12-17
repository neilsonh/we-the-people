import os
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())
os.environ.pop("CONGRESS_API_KEY", None)

from core import congress, fetch
from federal.votes import jobs, rollcalls
from federal.votes.samples import HOUSE, SENATE
from testing import Case


class VoteParseTests(Case):
    def test_house_roll_call_is_normalized(self):
        roll, ballots = rollcalls.parse_house(HOUSE, "u")
        self.assertEqual(
            (roll["id"], roll["vote_date"], roll["vote_time"], roll["bill_id"], roll["category"]),
            ("h119-2-93", "2026-03-18", "17:21", "hr556-119", "passage"),
        )
        self.assertEqual([b["position"] for b in ballots], ["yea", "not_voting", "yea", "nay", "nay"])

    def test_senate_nomination_maps_lis_ids_and_reports_unknown(self):
        conn = self.seeded()
        roll, ballots = rollcalls.parse_senate(SENATE, "u")
        self.assertEqual(
            (roll["id"], roll["vote_date"], roll["vote_time"], roll["nomination"], roll["bill_id"], roll["category"]),
            ("s119-2-282", "2026-12-01", "17:00", "PN1272-7", None, "nomination"),
        )
        saved, unknown = rollcalls.save(conn, roll, ballots)
        self.assertEqual((saved, unknown), (1, ["S999"]))
        self.assertEqual(conn.execute("SELECT bioguide_id, position FROM votes").fetchone()[:], ("S1", "nay"))

    def test_bill_ids_from_vote_records(self):
        cases = {
            "H R 556": "hr556-119",
            "H RES 122": "hres122-119",
            "S.J.Res. 221": "sjres221-119",
            "H CON RES 7": "hconres7-119",
            "S. 12": "s12-119",
            "QUORUM": None,
            "PN1272-7": None,
            "": None,
        }
        for raw, want in cases.items():
            self.assertEqual(rollcalls.bill_id(raw, 119), want, raw)

    def test_categories(self):
        cases = {
            ("On Motion to Suspend the Rules and Pass", ""): "passage",
            ("On Agreeing to the Resolution", "Providing for consideration of H.R. 9"): "procedural",
            ("On Agreeing to the Amendment", ""): "amendment",
            ("On Passage", "Clean Water Amendments Act"): "passage",
            ("On Motion to Concur in the Senate Amendment", ""): "passage",
            ("On Ordering the Previous Question", ""): "procedural",
            ("On the Cloture Motion", ""): "cloture",
            ("Election of the Speaker", ""): "election",
            ("Call of the House", "QUORUM"): "other",
            ("On Overriding the Veto", ""): "veto_override",
            ("On the Motion to Proceed", ""): "procedural",
        }
        for (q, d), want in cases.items():
            self.assertEqual(rollcalls.category(q, d), want, q)

    def test_congress_year_math(self):
        self.assertEqual(
            (
                congress.congress_for_year(2025),
                congress.congress_for_year(2026),
                congress.session_for_year(2026),
                congress.year_for(119, 1),
                congress.year_for(119, 2),
            ),
            (119, 119, 2, 2025, 2026),
        )


class SenateSyncTests(Case):
    def setUp(self):
        self.real_fetch, self.real_archive = jobs.fetch, jobs.archive
        self.urls = []
        jobs.archive = lambda *a: None

    def tearDown(self):
        jobs.fetch, jobs.archive = self.real_fetch, self.real_archive

    def fake(self, numbers):
        menu = (
            "<vote_summary><votes>"
            + "".join(f"<vote><vote_number>{n:05d}</vote_number></vote>" for n in numbers)
            + "</votes></vote_summary>"
        )

        def fetch(conn, source, url, body=None, delay=None, missing_ok=False, headers=None):
            self.urls.append(url)
            if "vote_menu" in url:
                return menu
            _, session, number = url.rsplit("/", 1)[1][: -len(".xml")].split("_")[1:]
            return SENATE.replace(
                "<vote_number>282</vote_number>", f"<vote_number>{int(number)}</vote_number>"
            ).replace("<session>2</session>", f"<session>{session}</session>")

        jobs.fetch = fetch

    def test_fetches_only_missing_votes_oldest_first_up_to_the_cap(self):
        self.fake([5, 1, 2, 3, 4])
        conn = self.seeded()
        conn.execute(
            "INSERT INTO roll_calls (id, chamber, congress, session, number, vote_date, category, source_url) "
            "VALUES ('s119-2-1', 'senate', 119, 2, 1, '2026-01-05', 'other', 'u')"
        )
        added, unknown = jobs.sync_senate(conn, 119, 2, time.time() + 30, limit=2)
        self.assertEqual(added, 2)
        self.assertEqual(unknown, ["S999"])
        self.assertEqual([u.rsplit("_", 1)[1] for u in self.urls[1:]], ["00002.xml", "00003.xml"])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM roll_calls WHERE chamber='senate'").fetchone()[0], 3)

    def test_cap_is_shared_across_sessions(self):
        self.fake([1, 2, 3])
        real_house = jobs.sync_house
        jobs.sync_house = lambda *a: 0
        try:
            result = jobs.sync_votes(self.seeded(), time.time() + 30, today=date(2026, 12, 9), senate_max=4)
        finally:
            jobs.sync_house = real_house
        self.assertEqual(result["senate"], 4)
        self.assertEqual(sum("vote_menu" in u for u in self.urls), 2)

    def test_the_quick_update_reads_only_this_year(self):
        self.fake([1, 2])
        years = []
        real_house = jobs.sync_house
        jobs.sync_house = lambda conn, year, deadline: years.append(year) or 3
        self.addCleanup(setattr, jobs, "sync_house", real_house)
        result = jobs.latest_votes_job(self.seeded(), time.time() + 30, today=date(2026, 12, 9))
        self.assertEqual((years, result["house"], result["senate"]), ([2026], 3, 2))
        self.assertEqual(sum("vote_menu" in u for u in self.urls), 1)

    def test_block_records_what_the_site_said(self):
        real = fetch.scraper.request
        fetch.scraper.request = lambda *a, **k: (403, b"<html><h1>Access Denied</h1> Reference #18.abc</html>")
        self.addCleanup(setattr, fetch.scraper, "request", real)
        conn = self.seeded()
        with self.assertRaises(fetch.Blocked):
            fetch.fetch(conn, "senate.gov", "https://www.senate.gov/x.xml", delay=(0, 0))
        row = conn.execute("SELECT paused_until, last_error FROM source_state WHERE source='senate.gov'").fetchone()
        self.assertIsNotNone(row["paused_until"])
        self.assertIn("Access Denied Reference #18.abc", row["last_error"])


class ImportArchivedTests(Case):
    def test_archived_xml_loads_without_fetching(self):
        import gzip

        conn = self.seeded()
        with tempfile.TemporaryDirectory() as tmp:
            day = Path(tmp) / "senate.gov" / "2026-12-09"
            day.mkdir(parents=True)
            for name, xml in (("119_2_282_120000", SENATE), ("2026_roll93_120000", HOUSE), ("junk", "<html/>")):
                with gzip.open(day / f"{name}.gz", "wt", encoding="utf-8") as f:
                    f.write(xml)
            result = jobs.import_archived(conn, tmp)
        self.assertEqual((result["senate"], result["house"], result["skipped"]), (1, 1, 1))
        self.assertEqual(result["unknown_senators"], ["S999"])
        url = conn.execute("SELECT source_url FROM roll_calls WHERE id='s119-2-282'").fetchone()[0]
        self.assertEqual(url, "https://www.senate.gov/legislative/LIS/roll_call_votes/vote1192/vote_119_2_00282.xml")
        self.assertEqual(
            conn.execute("SELECT source_url FROM roll_calls WHERE id='h119-2-93'").fetchone()[0],
            "https://clerk.house.gov/evs/2026/roll093.xml",
        )


if __name__ == "__main__":
    unittest.main()
