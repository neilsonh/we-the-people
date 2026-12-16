import io
import json
import os
import tempfile
import unittest
import zipfile
from datetime import date

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from federal.campaigns import jobs, store
from federal.members import legislators
from testing import Case, person

WEBALL = (
    "H4UT01001|ABLE, ANN|I|1|REP|500000.5|0|300000|0|10000|210000.5|0|25000|0|0|0|0|400000|UT|01||||||"
    "45000|5000|09/30/2026|0|0\n"
)
PAS2 = (
    "C00000001|N|Q3|P2026|202610159000000001|24K|PAC|ACME PAC|SALT LAKE CITY|UT|84101|||07152026|2500|"
    "C00000009|H4UT01001|T1|1|||9000000000000000001\n"
    "C00000001|N|Q3|P2026|202610159000000001|24K|PAC|ACME PAC|SALT LAKE CITY|UT|84101|||07152026|2500|"
    "C00000009|H4UT01001|T1|1|||9000000000000000001\n"
)


def zipped(text):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("data.txt", text)
    return buffer.getvalue()


class CampaignTests(Case):
    def with_fec_ids(self):
        conn = self.seeded()
        ann = person("A1", "Ann", "Able", "Republican")
        ann["id"]["fec"] = ["H4UT01001"]
        legislators.save_members(conn, json.dumps([ann]))
        return conn

    def test_totals_link_to_the_member_through_fec_id(self):
        conn = self.with_fec_ids()
        store.replace(conn, "weball", 2026, zipped(WEBALL))
        row = conn.execute("SELECT * FROM member_campaign_money").fetchone()
        self.assertEqual(
            (row["bioguide_id"], row["receipts"], row["pac_contributions"], row["own_money"], row["coverage_end"]),
            ("A1", 500000.5, 45000.0, 25000.0, "2026-09-30"),
        )

    def test_reloading_replaces_the_cycle_and_skips_repeated_rows(self):
        conn = self.with_fec_ids()
        for _ in range(2):
            self.assertEqual(store.replace(conn, "pas2", 2026, zipped(PAS2)), 1)
        row = conn.execute("SELECT cand_id, amount, given_date, name FROM campaign_contributions").fetchone()
        self.assertEqual(tuple(row), ("H4UT01001", 2500.0, "2026-07-15", "ACME PAC"))

    def test_a_changed_file_layout_stops_the_load(self):
        conn = self.seeded()
        with self.assertRaisesRegex(ValueError, "expected 30"):
            store.replace(conn, "weball", 2026, zipped("H4UT01001|ABLE, ANN\n"))

    def test_only_due_files_are_downloaded(self):
        conn = self.seeded()
        asked = []
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        jobs.fetch = lambda conn, source, url, **k: asked.append(url) or None
        jobs.campaigns_job(conn, today=date(2026, 12, 15))
        self.assertEqual(len(asked), 12)
        store.replace(conn, "weball", 2026, zipped(WEBALL))
        asked.clear()
        jobs.campaigns_job(conn, today=date(2026, 12, 15))
        self.assertNotIn("weball26", " ".join(asked))
        self.assertEqual(jobs.current_cycle(date(2025, 3, 1)), 2026)

    def test_a_past_cycle_refreshes_monthly_until_it_settles_then_never_again(self):
        conn = self.seeded()

        def loaded(day):
            conn.execute("DELETE FROM campaign_loads")
            conn.execute(
                "INSERT INTO campaign_loads (cycle, file, loaded_at, row_count) VALUES (2026, 'weball', ?, 1)",
                (f"{day}T12:00:00Z",),
            )

        loaded("2027-01-02")
        self.assertFalse(jobs.due(conn, 2026, "weball", date(2027, 1, 20)))
        self.assertTrue(jobs.due(conn, 2026, "weball", date(2027, 2, 5)))
        loaded("2027-06-10")
        self.assertTrue(jobs.due(conn, 2026, "weball", date(2027, 7, 1)))
        loaded("2027-07-01")
        self.assertFalse(jobs.due(conn, 2026, "weball", date(2027, 8, 15)))
        self.assertFalse(jobs.due(conn, 2026, "weball", date(2031, 1, 1)))


if __name__ == "__main__":
    unittest.main()
