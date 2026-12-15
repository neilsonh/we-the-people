import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from states import jobs, openstates
from testing import Case

HEADER = (
    "id,name,current_party,current_district,current_chamber,given_name,family_name,gender,email,biography,"
    "birth_date,death_date,image,links,sources,capitol_address,capitol_voice,capitol_fax,district_address,"
    "district_voice,district_fax,twitter,youtube,instagram,facebook,wikidata\n"
)
VERMONT = HEADER + (
    "ocd-person/1,Ann Able,Democratic,Chittenden-17,lower,Ann,Able,Female,ann@leg.vt.gov,,1970-02-03,,"
    "https://leg.vt.gov/ann.jpg,https://leg.vt.gov/ann;https://ballotpedia.org/Ann_Able,,State House,802-555-0100,,,,,"
    "annable,,,annable,\n"
    "ocd-person/2,Bo Baker,Republican,Chittenden-17,lower,Bo,Baker,Male,,,,,,,,,,,,,,,,,,\n"
)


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
                ("facebook", "annable"),
                ("twitter", "annable"),
                ("website", "https://ballotpedia.org/Ann_Able"),
                ("website", "https://leg.vt.gov/ann"),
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
        asked = []
        jobs.fetch = lambda conn, source, url, **k: asked.append(url) or VERMONT
        self.assertEqual(jobs.states_job(conn)["states"], 52)
        self.assertEqual(len(asked), 52)


if __name__ == "__main__":
    unittest.main()
