import io
import os
import tarfile
import tempfile
import unittest
from datetime import date

import yaml

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from state.people import committees, jobs, openstates
from testing import Case

TODAY = "2026-12-17"
ANN = {
    "id": "ocd-person/1",
    "name": "Ann Able",
    "given_name": "Ann",
    "family_name": "Able",
    "gender": "Female",
    "email": "ann@leg.vt.gov",
    "birth_date": date(1970, 2, 3),
    "party": [{"name": "Democratic"}],
    "roles": [
        {"type": "lower", "district": "Chittenden-17", "start_date": "2025-01-08"},
        {"type": "lower", "district": "Chittenden-9", "start_date": "2023-01-04", "end_date": "2025-01-08"},
    ],
    "offices": [{"classification": "capitol", "address": "State House", "voice": "802-555-0100"}],
    "links": [{"url": "https://leg.vt.gov/ann"}, {"url": "https://ballotpedia.org/Ann_Able"}],
    "sources": [
        {"url": "https://en.wikipedia.org/wiki/Ann_Able_(politician)"},
        {"url": "https://justfacts.votesmart.org/candidate/biography/29901/ann-able"},
    ],
    "ids": {"twitter": "annable", "facebook": "annable"},
}
BO = {
    "id": "ocd-person/2",
    "name": "Bo Baker",
    "party": [{"name": "Republican"}],
    "roles": [{"type": "lower", "district": 17, "start_date": "2025-01-08"}],
}
GOVERNOR = {
    "id": "ocd-person/g",
    "name": "Greg Abbott",
    "party": [{"name": "Republican"}],
    "roles": [{"type": "governor", "start_date": "2023-01-17", "end_date": "2027-01-19"}],
    "offices": [{"classification": "capitol", "voice": "512-463-0001"}],
}
LIEUTENANT = {
    "id": "ocd-person/lt",
    "name": "Dan Patrick",
    "party": [{"name": "Republican"}],
    "roles": [{"type": "lt_governor", "start_date": "2023-01-17", "end_date": "2027-01-19"}],
}


def legislator(number, start, chamber="lower"):
    return {
        "id": f"ocd-person/n{number}",
        "name": f"Person {number}",
        "party": [{"name": "Democratic"}],
        "roles": [{"type": chamber, "district": str(number), "start_date": start}],
    }


EDUCATION = {
    "id": "ocd-organization/a",
    "name": "Education",
    "chamber": "lower",
    "links": [{"url": "https://leg.vt.gov/all"}, {"url": "https://leg.vt.gov/education", "note": "homepage"}],
    "members": [
        {"name": "Ann Able", "role": "Chair", "person_id": "ocd-person/1"},
        {"name": "Kase Long", "role": "ranking  member"},
    ],
}


def archive(people_by_state, committees_by_state):
    entries = [
        (s, "legislature" if p["roles"][0]["type"] in openstates.LEGISLATIVE else "executive", p)
        for s, people in people_by_state.items()
        for p in people
    ]
    entries += [(s, "committees", c) for s, panels in committees_by_state.items() for c in panels]
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as files:
        for i, (state, folder, record) in enumerate(entries):
            body = yaml.safe_dump(record).encode()
            entry = tarfile.TarInfo(f"people-main/data/{state}/{folder}/{i}.yml")
            entry.size = len(body)
            files.addfile(entry, io.BytesIO(body))
    return out.getvalue()


class StatePeopleTests(Case):
    def test_legislators_load_with_current_district_contacts_terms_and_links(self):
        conn = self.seeded()
        self.assertEqual(jobs.save_state(conn, "vt", [ANN, BO], "now", TODAY), (2, 0))
        rows = conn.execute(
            "SELECT id, state, district, party, capitol_phone, email, birth_date, term_start FROM state_people ORDER BY id"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in rows],
            [
                (
                    "ocd-person/1",
                    "VT",
                    "Chittenden-17",
                    "Democratic",
                    "802-555-0100",
                    "ann@leg.vt.gov",
                    "1970-02-03",
                    "2025-01-08",
                ),
                ("ocd-person/2", "VT", "17", "Republican", None, None, None, "2025-01-08"),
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

    def test_someone_who_leaves_is_marked_out_and_comes_back_with_the_same_record(self):
        conn = self.seeded()
        office = lambda: dict(conn.execute("SELECT id, in_office FROM state_people").fetchall())
        jobs.save_state(conn, "vt", [ANN, BO], "now", TODAY)
        jobs.save_state(conn, "vt", [ANN], "later", TODAY)
        self.assertEqual(office(), {"ocd-person/1": 1, "ocd-person/2": 0})
        jobs.save_state(conn, "vt", [ANN, BO], "later still", TODAY)
        self.assertEqual(office(), {"ocd-person/1": 1, "ocd-person/2": 1})

    def test_officials_keep_their_title_and_go_when_their_term_ends(self):
        conn = self.seeded()
        self.assertEqual(jobs.save_state(conn, "tx", [BO, GOVERNOR, LIEUTENANT], "now", TODAY), (1, 2))
        officials = "SELECT name, title, term_end FROM state_people WHERE chamber = 'executive' AND in_office = 1"
        self.assertEqual(
            [tuple(r) for r in conn.execute(officials + " ORDER BY name").fetchall()],
            [("Dan Patrick", "Lieutenant Governor", "2027-01-19"), ("Greg Abbott", "Governor", "2027-01-19")],
        )
        jobs.save_state(conn, "tx", [BO, GOVERNOR, LIEUTENANT], "later", "2027-01-19")
        self.assertEqual(conn.execute(officials).fetchall(), [])

    def test_dc_has_a_mayor(self):
        self.assertEqual(openstates.title("governor", "dc"), "Mayor")
        self.assertEqual(openstates.title("governor", "tx"), "Governor")
        self.assertEqual(openstates.title("secretary of state", "tx"), "Secretary Of State")

    def test_a_state_with_no_legislators_stops_only_that_state(self):
        conn = self.seeded()
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        everyone = {s: [legislator(i, "2025-01-08")] for i, s in enumerate(openstates.JURISDICTIONS) if s != "ga"}
        panels = {s: [EDUCATION | {"id": f"ocd-organization/{s}"}] for s in openstates.JURISDICTIONS if s != "tx"}
        jobs.fetch = lambda conn, source, url, **k: archive(everyone, panels | {"us": [EDUCATION]})
        with self.assertRaisesRegex(
            IOError, r"2 state lists could not be read.*ga: .*no sitting legislators.*tx: .*no committees"
        ):
            jobs.states_job(conn, date(2026, 10, 1))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_people").fetchone()[0], 51)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_committees").fetchone()[0], 51)


class RosterDateTests(Case):
    def changed_on(self, conn):
        return dict(conn.execute("SELECT state, changed_on FROM state_rosters").fetchall())

    def test_the_first_load_claims_no_date(self):
        conn = self.seeded()
        jobs.save_state(conn, "vt", [ANN, BO], "now", TODAY)
        self.assertEqual(self.changed_on(conn), {})

    def test_the_date_moves_only_when_the_people_do(self):
        conn = self.seeded()
        jobs.save_state(conn, "vt", [ANN, BO, GOVERNOR], "now", "2026-12-01")
        jobs.save_state(conn, "vt", [ANN, BO], "now", "2026-12-02")
        jobs.save_state(conn, "vt", [ANN | {"image": "https://leg.vt.gov/ann.jpg"}, BO], "now", "2026-12-03")
        self.assertEqual(self.changed_on(conn), {})
        jobs.save_state(conn, "vt", [ANN], "now", "2026-12-04")
        self.assertEqual(self.changed_on(conn), {"VT": "2026-12-04"})
        jobs.save_state(conn, "vt", [ANN], "now", "2026-12-05")
        self.assertEqual(self.changed_on(conn), {"VT": "2026-12-04"})
        jobs.save_state(conn, "vt", [ANN | {"party": [{"name": "Republican"}]}], "now", "2026-12-06")
        self.assertEqual(self.changed_on(conn), {"VT": "2026-12-06"})


class StateCommitteeTests(Case):
    def active(self, conn):
        return dict(conn.execute("SELECT name, active FROM state_committees").fetchall())

    def test_committees_load_with_roles_and_the_official_page(self):
        conn = self.seeded()
        self.assertEqual(jobs.save_committees(conn, "vt", [EDUCATION], "now", TODAY), (1, 2))
        row = conn.execute("SELECT state, chamber, name, url FROM state_committees").fetchone()
        self.assertEqual(tuple(row), ("VT", "lower", "Education", "https://leg.vt.gov/education"))
        found = conn.execute("SELECT person_id, name, role FROM state_committee_members ORDER BY position").fetchall()
        self.assertEqual(
            [tuple(r) for r in found],
            [("ocd-person/1", "Ann Able", "chair"), (None, "Kase Long", "ranking member")],
        )

    def test_only_an_exact_copy_is_dropped(self):
        copy = EDUCATION | {"id": "ocd-organization/b"}
        other = EDUCATION | {"id": "ocd-organization/c", "members": EDUCATION["members"][:1]}
        rows, _ = committees.committees([copy, other, EDUCATION], "vt", "now")
        self.assertEqual({r["id"] for r in rows}, {"ocd-organization/a", "ocd-organization/c"})

    def test_a_committee_that_ends_is_kept_but_not_active(self):
        conn = self.seeded()
        rules = EDUCATION | {"id": "ocd-organization/r", "name": "Rules"}
        jobs.save_committees(conn, "vt", [EDUCATION, rules], "now", TODAY)
        jobs.save_committees(conn, "vt", [EDUCATION], "later", TODAY)
        self.assertEqual(self.active(conn), {"Education": 1, "Rules": 0})
        jobs.save_committees(conn, "vt", [EDUCATION, rules], "later still", TODAY)
        self.assertEqual(self.active(conn), {"Education": 1, "Rules": 1})

    def test_the_committee_date_moves_only_when_the_seats_do(self):
        conn = self.seeded()
        dates = lambda: [tuple(r) for r in conn.execute("SELECT changed_on, committees_changed_on FROM state_rosters")]
        jobs.save_committees(conn, "vt", [EDUCATION], "now", "2026-12-01")
        jobs.save_committees(conn, "vt", [EDUCATION | {"links": []}], "now", "2026-12-02")
        self.assertEqual(dates(), [])
        jobs.save_committees(conn, "vt", [EDUCATION | {"members": EDUCATION["members"][:1]}], "now", "2026-12-03")
        self.assertEqual(dates(), [(None, "2026-12-03")])


if __name__ == "__main__":
    unittest.main()
