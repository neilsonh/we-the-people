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

from lobbying import jobs, lda, store
from testing import Case

FILING = {
    "filing_uuid": "f-1",
    "filing_year": 2026,
    "filing_period": "third_quarter",
    "filing_type": "Q3",
    "filing_type_display": "3rd Quarter - Report",
    "income": "40000.00",
    "expenses": None,
    "dt_posted": "2026-10-20T10:00:00-04:00",
    "filing_document_url": "https://lda.gov/filings/public/filing/f-1/print/",
    "registrant": {"id": 7, "name": "ACME STRATEGIES", "description": "lobbying firm"},
    "client": {"id": 9, "name": "CITY OF EXAMPLE", "general_description": "city", "state": "UT"},
    "lobbying_activities": [
        {
            "general_issue_code": "TRA",
            "general_issue_code_display": "Transportation",
            "description": "H.R. 1, S.2847 and HR 1 again; highway funding",
            "lobbyists": [
                {
                    "lobbyist": {"id": 3, "first_name": "PAT", "last_name": "LEE"},
                    "covered_position": "Chief of Staff, Rep. Able",
                    "new": True,
                }
            ],
            "government_entities": [{"id": 2, "name": "HOUSE OF REPRESENTATIVES"}],
        }
    ],
}
REPORT = {
    "filing_uuid": "c-1",
    "filing_year": 2026,
    "filing_period": "mid_year",
    "filer_type": "lobbyist",
    "dt_posted": "2026-07-30T10:00:00-04:00",
    "no_contributions": False,
    "registrant": {"id": 7, "name": "ACME STRATEGIES"},
    "lobbyist": {"id": 3, "first_name": "PAT", "last_name": "LEE"},
    "contribution_items": [
        {
            "contribution_type": "feca",
            "contributor_name": "SELF",
            "payee_name": "ANN ABLE FOR CONGRESS",
            "honoree_name": "The Honorable Ann Able",
            "amount": "1000.00",
            "date": "2026-05-01",
        },
        {
            "contribution_type": "feca",
            "contributor_name": "SELF",
            "payee_name": "FRIENDS OF BO",
            "honoree_name": "Congressman Bobby Baker",
            "amount": "500.00",
            "date": "2026-05-02",
        },
        {
            "contribution_type": "feca",
            "contributor_name": "SELF",
            "payee_name": "SOMEONE FOR SENATE",
            "honoree_name": "Federal Candidate Zed Zane",
            "amount": "250.00",
            "date": "2026-05-03",
        },
    ],
}


class LobbyingTests(Case):
    def conn_with_members(self):
        conn = self.seeded()
        conn.execute("UPDATE members SET nickname='Bobby' WHERE bioguide_id='B1'")
        return conn

    def test_bills_named_in_an_activity_are_linked_once_each(self):
        parsed = lda.parse_filing(FILING)
        self.assertEqual([b["bill_id"] for b in parsed["bills"]], ["hr1-119", "s2847-119"])
        self.assertEqual(parsed["filing"]["income"], 40000.0)
        self.assertEqual(parsed["lobbyists"][0]["covered_position"], "Chief of Staff, Rep. Able")

    def test_donations_link_only_to_one_clear_member(self):
        conn = self.conn_with_members()
        parsed = lda.parse_contributions(REPORT, lda.member_index(conn))
        self.assertEqual(
            [(i["bioguide_id"], i["matched_by"]) for i in parsed["items"]],
            [("A1", "honoree name"), ("B1", "honoree name"), (None, None)],
        )

    def test_donations_link_through_the_members_campaign_committee(self):
        conn = self.conn_with_members()
        conn.execute("INSERT INTO member_fec_ids VALUES ('C1', 'H6UT01001')")
        conn.execute(
            "INSERT INTO campaign_committees (cycle, cmte_id, name, cand_id) VALUES (2026, 'C001', 'CY COLE FOR UTAH', 'H6UT01001')"
        )
        report = {
            **REPORT,
            "contribution_items": [{**REPORT["contribution_items"][2], "payee_name": "Cy Cole for Utah"}],
        }
        store.save_contributions(conn, lda.parse_contributions(report, {"names": {}, "committees": {}}))
        self.assertEqual(store.rematch(conn, lda.member_index(conn), lda.match_member), 1)
        row = conn.execute("SELECT bioguide_id, matched_by FROM lobbying_contributions").fetchone()
        self.assertEqual(tuple(row), ("C1", "payee committee"))

    def test_saving_twice_replaces_children(self):
        conn = self.conn_with_members()
        for _ in range(2):
            store.save_filing(conn, lda.parse_filing(FILING))
            store.save_contributions(conn, lda.parse_contributions(REPORT, lda.member_index(conn)))
        counts = [
            conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("lobbying_filings", "lobbying_bills", "lobbying_activity_lobbyists", "lobbying_contributions")
        ]
        self.assertEqual(counts, [1, 2, 1, 3])

    def test_job_resumes_after_the_newest_saved_filing(self):
        conn = self.conn_with_members()
        asked = []

        def fake(conn, source, url, **kw):
            asked.append(url)
            kind = [FILING] if "/filings/" in url else [REPORT]
            return json.dumps({"results": kind, "next": None})

        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        jobs.fetch = fake
        self.addCleanup(setattr, jobs, "ANONYMOUS_DELAY", jobs.ANONYMOUS_DELAY)
        jobs.ANONYMOUS_DELAY = (0, 0)
        result = jobs.lobbying_job(conn, time.time() + 30, today=date(2026, 12, 9))
        self.assertEqual(result["filings_2026"], {"saved": 1, "finished": True})
        asked.clear()
        jobs.lobbying_job(conn, time.time() + 30, today=date(2026, 12, 9))
        self.assertIn("filing_dt_posted_after=2026-10-20T09:00:00-04:00", [u for u in asked if "2026" in u][0])


if __name__ == "__main__":
    unittest.main()
