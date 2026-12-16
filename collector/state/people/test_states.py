import json
import os
import tempfile
import unittest

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from state.people import jobs, openstates
from testing import Case

HEADER = (
    "id,name,current_party,current_district,current_chamber,given_name,family_name,gender,email,biography,"
    "birth_date,death_date,image,links,sources,capitol_address,capitol_voice,capitol_fax,district_address,"
    "district_voice,district_fax,twitter,youtube,instagram,facebook,wikidata\n"
)
VERMONT = HEADER + (
    "ocd-person/1,Ann Able,Democratic,Chittenden-17,lower,Ann,Able,Female,ann@leg.vt.gov,,1970-02-03,,"
    "https://leg.vt.gov/ann.jpg,https://leg.vt.gov/ann;https://ballotpedia.org/Ann_Able,"
    "https://en.wikipedia.org/wiki/Ann_Able_(politician);https://justfacts.votesmart.org/candidate/biography/29901/ann-able,"
    "State House,802-555-0100,,,,,"
    "annable,,,annable,\n"
    "ocd-person/2,Bo Baker,Republican,Chittenden-17,lower,Bo,Baker,Male,,,,,,,,,,,,,,,,,,\n"
)


TEXAS = json.dumps(
    {
        "results": [
            {
                "id": "ocd-person/g",
                "name": "Greg Abbott",
                "party": "Republican",
                "email": "",
                "image": "https://gov.texas.gov/abbott.jpg",
                "current_role": {"title": "Governor", "org_classification": "executive"},
                "offices": [{"classification": "capitol", "voice": "512-463-0001", "address": "P.O. Box 12068"}],
                "links": [{"url": "https://gov.texas.gov/"}],
            },
            {
                "id": "ocd-person/lt",
                "name": "Dan Patrick",
                "party": "Republican",
                "current_role": {"title": "Lt_Governor"},
            },
        ],
        "pagination": {"page": 1, "max_page": 1},
    }
)


def answer(url):
    return TEXAS if "v3.openstates.org" in url else VERMONT


class StatePeopleTests(Case):
    def test_legislators_load_with_text_districts_contacts_and_links(self):
        conn = self.seeded()
        self.assertEqual(jobs.save_state(conn, "vt", VERMONT, "now"), 2)
        rows = conn.execute(
            "SELECT id, state, district, party, capitol_phone, email FROM state_people ORDER BY id"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in rows],
            [
                ("ocd-person/1", "VT", "Chittenden-17", "Democratic", "802-555-0100", "ann@leg.vt.gov"),
                ("ocd-person/2", "VT", "Chittenden-17", "Republican", None, None),
            ],
        )
        links = conn.execute(
            "SELECT kind, value FROM state_person_links WHERE id = 'ocd-person/1' ORDER BY 1, 2"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in links],
            [
                ("ballotpedia", "Ann Able"),
                ("facebook", "annable"),
                ("twitter", "annable"),
                ("votesmart", "29901"),
                ("website", "https://ballotpedia.org/Ann_Able"),
                ("website", "https://leg.vt.gov/ann"),
                ("wikipedia", "Ann Able (politician)"),
            ],
        )

    def test_someone_dropped_from_the_file_is_marked_out_of_office(self):
        conn = self.seeded()
        jobs.save_state(conn, "vt", VERMONT, "now")
        jobs.save_state(conn, "vt", VERMONT.split("ocd-person/2")[0].rstrip("\n") + "\n", "later")
        office = dict(conn.execute("SELECT id, in_office FROM state_people").fetchall())
        self.assertEqual(office, {"ocd-person/1": 1, "ocd-person/2": 0})

    def test_a_changed_or_empty_file_stops_the_load(self):
        with self.assertRaises(ValueError):
            openstates.people("id,name\nocd-person/1,Ann\n", "vt")
        with self.assertRaises(ValueError):
            openstates.people(HEADER, "vt")

    def test_every_state_dc_and_puerto_rico_are_fetched(self):
        conn = self.seeded()
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        self.addCleanup(setattr, jobs, "setting", jobs.setting)
        jobs.setting = lambda name: None
        asked = []
        jobs.fetch = lambda conn, source, url, **k: asked.append(url) or answer(url)
        result = jobs.states_job(conn)
        self.assertEqual((result["states"], len(asked)), (52, 52))
        self.assertEqual(result["statewide_officials"], "skipped: no OPENSTATES_API_KEY")

    def test_one_failed_state_does_not_stop_the_others_and_the_run_still_fails(self):
        conn = self.seeded()
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        self.addCleanup(setattr, jobs, "setting", jobs.setting)
        jobs.setting = lambda name: "key"
        asked = []

        def flaky(conn, source, url, **k):
            asked.append(url)
            if "jurisdiction=ga&" in url:
                raise IOError("v3.openstates.org: HTTP 502")
            return answer(url)

        jobs.fetch = flaky
        with self.assertRaisesRegex(IOError, r"1 of the Open States downloads failed.*ga officials"):
            jobs.states_job(conn)
        self.assertEqual(len(asked), 104)
        officials = conn.execute("SELECT COUNT(*) FROM state_people WHERE chamber = 'executive'").fetchone()[0]
        self.assertEqual(officials, 2)

    def test_statewide_officials_keep_their_title_and_capitol_office_beside_legislators(self):
        conn = self.seeded()
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        jobs.fetch = lambda conn, source, url, **k: answer(url)
        jobs.save_state(conn, "tx", VERMONT, "now")
        self.assertEqual(jobs.save_executives(conn, "tx", "key", "now"), 2)
        jobs.save_state(conn, "tx", VERMONT, "later")
        rows = conn.execute(
            "SELECT name, title, capitol_phone, in_office FROM state_people WHERE chamber = 'executive' ORDER BY name"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in rows],
            [("Dan Patrick", "Lieutenant Governor", None, 1), ("Greg Abbott", "Governor", "512-463-0001", 1)],
        )
        link = conn.execute("SELECT value FROM state_person_links WHERE id = 'ocd-person/g'").fetchone()[0]
        self.assertEqual(link, "https://gov.texas.gov/")


if __name__ == "__main__":
    unittest.main()
