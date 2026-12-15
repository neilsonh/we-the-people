import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())
os.environ.pop("CONGRESS_API_KEY", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bills import billstatus
from bills.samples import BILL
from members import legislators
from testing import Case, person
from votes import rollcalls
from votes.samples import HOUSE


class StatsTests(Case):
    def test_missed_and_with_party(self):
        conn = self.seeded()
        rollcalls.save(conn, *rollcalls.parse_house(HOUSE, "u"))
        stats = {
            r["bioguide_id"]: (r["missed_pct"], r["with_party_pct"])
            for r in conn.execute("SELECT * FROM member_vote_stats")
        }
        self.assertEqual(stats["B1"], (100.0, None))
        self.assertEqual(stats["A1"], (0.0, 100.0))
        self.assertEqual(stats["C1"], (0.0, 0.0))
        self.assertEqual(stats["D1"], (0.0, 100.0))

    def test_bill_stats_count_law_and_bipartisan(self):
        conn = self.seeded()
        billstatus.save(conn, billstatus.parse_bill(BILL), "2026-01-01T00:00", "now")
        row = conn.execute("SELECT * FROM member_bill_stats WHERE bioguide_id='A1'").fetchone()
        self.assertEqual(
            (row["sponsored"], row["became_law"], row["bipartisan"], row["bipartisan_pct"]), (1, 1, 1, 100.0)
        )
        card = conn.execute("SELECT * FROM member_scorecard WHERE bioguide_id='A1'").fetchone()
        self.assertTrue(card["photo_url"].endswith("/A1.jpg"))

    def test_daily_activity_lists_passage_and_law(self):
        conn = self.seeded()
        rollcalls.save(conn, *rollcalls.parse_house(HOUSE, "u"))
        billstatus.save(conn, billstatus.parse_bill(BILL), "2026-01-01T00:00", "now")
        what = {(r["day"], r["what"]) for r in conn.execute("SELECT * FROM daily_activity")}
        self.assertTrue(
            {
                ("2026-03-18", "passage"),
                ("2025-07-04", "became_law"),
                ("2025-05-22", "passed_house"),
                ("2025-07-01", "passed_senate"),
            }
            <= what
        )


class MemberTests(Case):
    def test_members_terms_and_party_codes(self):
        conn = self.seeded()
        row = conn.execute("SELECT * FROM members WHERE bioguide_id='S1'").fetchone()
        self.assertEqual((row["party"], row["chamber"], row["lis_id"], row["in_office"]), ("D", "senate", "S428", 1))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM terms WHERE bioguide_id='A1'").fetchone()[0], 2)

    def test_profile_has_contact_details_service_and_next_election(self):
        conn = self.seeded()
        sue = person("S1", "Sue", "Sen", "Democrat", kind="sen", end="2031-01-03", lis="S428", state="MD")
        sue["terms"][0]["type"] = "rep"
        sue["terms"][-1] |= {
            "class": 1,
            "state_rank": "junior",
            "url": "https://www.sen.senate.gov",
            "contact_form": "https://www.sen.senate.gov/contact",
            "phone": "202-224-0000",
            "address": "1 Russell Senate Office Building Washington DC 20510",
        }
        legislators.save_members(conn, json.dumps([sue]))
        row = conn.execute("SELECT * FROM member_profile WHERE bioguide_id='S1'").fetchone()
        self.assertEqual(
            (row["website"], row["phone"], row["senate_class"], row["state_rank"]),
            ("https://www.sen.senate.gov", "202-224-0000", 1, "junior"),
        )
        self.assertEqual((row["term_end"], row["seat_election_year"]), ("2031-01-03", 2030))
        self.assertEqual((row["first_took_office"], row["in_chamber_since"]), ("2019-01-03", "2025-01-03"))

    def test_appointed_seat_is_up_at_the_special_election_that_ends_it(self):
        conn = self.seeded()
        husted = person("H1", "Jon", "Husted", "Republican", kind="sen", end="2026-12-15", state="OH")
        husted["terms"][-1]["how"] = "appointment"
        legislators.save_members(conn, json.dumps([husted]))
        row = conn.execute("SELECT * FROM member_profile WHERE bioguide_id='H1'").fetchone()
        self.assertEqual((row["took_seat_by"], row["seat_election_year"]), ("appointment", 2026))

    def test_links_to_other_sites_and_social_accounts(self):
        conn = self.seeded()
        ann = person("A1", "Ann", "Able", "Republican")
        ann["id"] |= {"fec": ["H0UT01000", "S2UT00000"], "wikipedia": "Ann Able", "govtrack": 400001}
        social = [
            {"id": {"bioguide": "A1"}, "social": {"twitter": "RepAble", "bluesky": "able.bsky.social"}},
            {"id": {"bioguide": "ZZ"}, "social": {"twitter": "Nobody"}},
        ]
        self.assertEqual(legislators.save_links(conn, json.dumps([ann]), json.dumps(social)), 6)
        legislators.save_links(conn, json.dumps([ann]), json.dumps(social[:1]))
        rows = conn.execute(
            "SELECT kind, value FROM member_links WHERE bioguide_id='A1' ORDER BY kind, value"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in rows],
            [
                ("bluesky", "able.bsky.social"),
                ("fec", "H0UT01000"),
                ("fec", "S2UT00000"),
                ("govtrack", "400001"),
                ("twitter", "RepAble"),
                ("wikipedia", "Ann Able"),
            ],
        )

    def test_people_who_left_before_this_congress_are_skipped(self):
        old = person("Z1", "Old", "Timer", "Republican", end="2023-01-03")
        old["terms"] = old["terms"][:1]
        self.assertEqual(legislators.member_rows([old], False), ([], []))

    def test_seat_history_keeps_every_holder_and_party_switches(self):
        conn = self.seeded()
        whig = {
            "id": {"bioguide": "W1"},
            "name": {"first": "Old", "last": "Whig"},
            "terms": [
                {
                    "type": "rep",
                    "start": "1841-05-31",
                    "end": "1843-03-03",
                    "state": "UT",
                    "district": 1,
                    "party": "Whig",
                }
            ],
        }
        switcher = person("A1", "Ann", "Able", "Republican")
        switcher["terms"][-1]["party_affiliations"] = [
            {"start": "2025-01-03", "end": "2025-06-01", "party": "Republican"},
            {"start": "2025-06-01", "end": "2027-01-03", "party": "Independent"},
        ]
        legislators.save_seat_history(conn, json.dumps([switcher]), json.dumps([whig]))
        rows = conn.execute(
            "SELECT name, party, previous_party, party_changed FROM seat_changes"
            " WHERE chamber='house' AND state='UT' AND district=1 ORDER BY start_date"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in rows],
            [
                ("Old Whig", "Whig", None, False),
                ("Ann Able", "Republican", "Whig", True),
                ("Ann Able", "Independent", "Republican", True),
            ],
        )

    def test_dropping_out_of_current_marks_not_in_office(self):
        conn = self.seeded()
        legislators.save_members(conn, json.dumps([person("A1", "Ann", "Able", "Republican")]))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM members WHERE in_office=1").fetchone()[0], 1)

    def test_committees_and_subcommittees(self):
        conn = self.seeded()
        committees = [
            {
                "thomas_id": "HSAG",
                "name": "Agriculture",
                "type": "house",
                "subcommittees": [{"thomas_id": "15", "name": "Forestry"}],
            }
        ]
        membership = {
            "HSAG15": [{"bioguide": "A1", "party": "majority", "rank": 1, "title": "Chairman"}],
            "XXXX": [{"bioguide": "A1"}],
        }
        self.assertEqual(legislators.save_committees(conn, json.dumps(committees), json.dumps(membership)), (2, 1))
        self.assertEqual(conn.execute("SELECT parent_id FROM committees WHERE id='HSAG15'").fetchone()[0], "HSAG")


class OfficialPhotoTests(Case):
    def test_official_photos_fill_in_by_bioguide(self):
        conn = self.seeded()
        page = json.dumps(
            {
                "members": [
                    {"bioguideId": "A1", "depiction": {"imageUrl": "https://www.congress.gov/img/member/a_200.jpg"}},
                    {"bioguideId": "B1"},
                ],
                "pagination": {},
            }
        )
        photos, more = legislators.official_photos(page)
        self.assertFalse(more)
        self.assertEqual(legislators.save_official_photos(conn, photos), 1)
        rows = dict(
            conn.execute("SELECT bioguide_id, official_photo_url FROM members WHERE bioguide_id IN ('A1', 'B1')")
        )
        self.assertEqual(rows, {"A1": "https://www.congress.gov/img/member/a_200.jpg", "B1": None})


if __name__ == "__main__":
    unittest.main()
