import json
import os
import tempfile
import time
import unittest
from datetime import date

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())
os.environ.pop("CONGRESS_API_KEY", None)

from federal.bills import billstatus, congress_api, jobs
from federal.bills.samples import BILL
from testing import Case


class BillTests(Case):
    def test_billstatus_parse(self):
        row, actions, summaries, cosponsors, links = billstatus.parse_bill(BILL)
        self.assertEqual(
            row["authority_statement"],
            "By Mr. SMUCKER:H.R. 1.Congress has the power to enact this legislation.The single subject of this legislation is taxes.",
        )
        self.assertEqual(links["reports"], ["H. Rept. 119-106"])
        self.assertEqual(links["estimates"][0]["url"], "https://www.cbo.gov/publication/61000")
        self.assertEqual(
            [(v["version"], v["version_date"], v["url"].rsplit("/", 1)[1]) for v in links["texts"]],
            [("enr", None, "BILLS-119hr1enr.xml"), ("ih", "2025-05-20T04:00:00Z", "BILLS-119hr1ih.xml")],
        )
        self.assertEqual(
            (
                row["id"],
                row["short_title"],
                row["sponsor_id"],
                row["passed_house_date"],
                row["passed_senate_date"],
                row["became_law_date"],
                row["law_number"],
            ),
            ("hr1-119", "One Big Beautiful Bill Act", "A1", "2025-05-22", "2025-07-01", "2025-07-04", "119-21"),
        )
        self.assertEqual(row["url"], "https://www.congress.gov/bill/119th-congress/house-bill/1")
        self.assertEqual([a["action_date"] for a in actions], sorted(a["action_date"] for a in actions))
        self.assertEqual(summaries[0]["text"], "One Big Beautiful Bill Act\n\nThis bill reduces taxes & more.")
        self.assertEqual(
            [(c["bioguide_id"], c["is_original"], c["withdrawn_date"]) for c in cosponsors],
            [("C1", 1, None), ("B1", 0, "2025-06-01")],
        )

    def test_amendments_keep_sponsor_target_and_roll_call(self):
        conn = self.seeded()
        for _ in range(2):
            billstatus.save(conn, billstatus.parse_bill(BILL), "m", "now")
        row = conn.execute("SELECT * FROM bill_amendments").fetchone()
        self.assertEqual(
            (
                row["id"],
                row["bill_id"],
                row["amends_amendment_id"],
                row["sponsor_id"],
                row["on_behalf_of_id"],
                row["chamber"],
                row["submitted_date"],
            ),
            ("samdt7030-119", "hr1-119", "samdt6883-119", "B1", "C1", "senate", "2026-11-19"),
        )
        actions = conn.execute("SELECT roll_call_id FROM bill_amendment_actions ORDER BY seq").fetchall()
        self.assertEqual([a[0] for a in actions], [None, "s119-2-268"])
        self.assertEqual(conn.execute("SELECT bioguide_id FROM bill_amendment_cosponsors").fetchall()[0][0], "C1")

    def test_saving_twice_replaces_children(self):
        conn = self.seeded()
        for _ in range(2):
            billstatus.save(conn, billstatus.parse_bill(BILL), "m", "now")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM bill_actions").fetchone()[0], 4)
        related = conn.execute("SELECT bill_id, related_id, relationship FROM bill_related").fetchall()
        self.assertEqual([tuple(r) for r in related], [("hr1-119", "s2-119", "Identical bill")])

    def test_govinfo_listing(self):
        text = json.dumps(
            {
                "files": [
                    {
                        "name": "BILLSTATUS-119hr152.xml",
                        "link": "https://x/BILLSTATUS-119hr152.xml",
                        "formattedLastModifiedTime": "13-Jul-2026 23:36",
                        "folder": False,
                    },
                    {"name": "readme.txt", "link": "x", "formattedLastModifiedTime": "1-Jan-2026 00:00"},
                ]
            }
        )
        self.assertEqual(
            billstatus.parse_listing(text),
            [{"path": "https://x/BILLSTATUS-119hr152.xml", "bill_id": "hr152-119", "modified": "2026-07-13T23:36:00Z"}],
        )

    def test_congress_api_list(self):
        text = json.dumps(
            {
                "bills": [
                    {
                        "congress": 119,
                        "type": "S",
                        "number": "4010",
                        "title": "T",
                        "latestAction": {"actionDate": "2026-03-05", "text": "Read twice"},
                        "updateDate": "2026-12-08",
                    }
                ],
                "pagination": {"count": 1},
            }
        )
        rows, more = congress_api.parse_bill_list(text)
        self.assertFalse(more)
        self.assertEqual(
            (rows[0]["bill_id"], rows[0]["path"]),
            ("s4010-119", "https://www.govinfo.gov/bulkdata/BILLSTATUS/119/s/BILLSTATUS-119s4010.xml"),
        )


class FallbackTests(Case):
    def setUp(self):
        self.calls = []
        self.real_fetch = jobs.fetch

    def tearDown(self):
        jobs.fetch = self.real_fetch
        os.environ.pop("CONGRESS_API_KEY", None)

    def fake(self, api_fails):
        def fetch(conn, source, url, body=None, delay=None, missing_ok=False, headers=None):
            self.calls.append(source)
            if source == "api.congress.gov":
                if api_fails:
                    raise IOError("api.congress.gov: HTTP 503")
                return json.dumps(
                    {
                        "bills": [
                            {
                                "congress": 119,
                                "type": "HR",
                                "number": "1",
                                "updateDate": "2026-12-08",
                                "latestAction": {"actionDate": "2026-12-08", "text": "x"},
                            }
                        ],
                        "pagination": {},
                    }
                )
            if "bulkdata/json" in url:
                return json.dumps(
                    {
                        "files": [
                            {
                                "name": "BILLSTATUS-119hr1.xml",
                                "link": "https://g/BILLSTATUS-119hr1.xml",
                                "formattedLastModifiedTime": "08-Dec-2026 10:00",
                            }
                        ]
                    }
                )
            return BILL

        jobs.fetch = fetch

    def test_api_failure_falls_back_to_govinfo_listing(self):
        os.environ["CONGRESS_API_KEY"] = "k"
        self.fake(api_fails=True)
        conn = self.seeded()
        conn.execute("INSERT INTO bill_files VALUES ('p', 'hr9-119', '2026-01-01', '2026-01-01')")
        result = jobs.bills_job(conn, time.time() + 30, 10, today=date(2026, 12, 9))
        self.assertIn("fell back", result["note"])
        self.assertEqual(result["fetched"], 1)
        self.assertEqual(conn.execute("SELECT short_title FROM bills").fetchone()[0], "One Big Beautiful Bill Act")

    def test_api_success_skips_listing_once_backfilled(self):
        os.environ["CONGRESS_API_KEY"] = "k"
        self.fake(api_fails=False)
        conn = self.seeded()
        conn.execute("INSERT INTO bill_files VALUES ('p', 'hr9-119', '2026-01-01', '2026-01-01')")
        result = jobs.bills_job(conn, time.time() + 30, 10, today=date(2026, 12, 9))
        self.assertEqual(result["note"], "api ok")
        self.assertNotIn("govinfo_queued", result)
        self.assertEqual(result["fetched"], 1)


class QueueTests(Case):
    def test_same_day_api_update_requeues_a_fetched_bill(self):
        conn = self.seeded()
        jobs.queue(conn, "p", "hr1-119", "2026-12-08T09:00")
        conn.execute("UPDATE bill_files SET fetched_modified='2026-12-08T10:00:00Z'")
        self.assertEqual(jobs.queue(conn, "p", "hr1-119", "2026-12-08"), 1)
        due = conn.execute("SELECT COUNT(*) FROM bill_files WHERE listed_modified > fetched_modified").fetchone()[0]
        self.assertEqual(due, 1)


if __name__ == "__main__":
    unittest.main()
