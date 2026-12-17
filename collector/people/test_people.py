import unittest

from people import identity, jobs
from testing import Case


def state_person(conn, key, name, links=(), state="OK", in_office=1):
    conn.execute(
        "INSERT INTO state_people (id, state, chamber, name, in_office, seen_at) VALUES (?, ?, 'lower', ?, ?, 'now')",
        (key, state, name, in_office),
    )
    for kind, value in links:
        conn.execute("INSERT INTO state_person_links (id, kind, value) VALUES (?, ?, ?)", (key, kind, value))


def member_link(conn, bioguide, kind, value):
    conn.execute("INSERT INTO member_links (bioguide_id, kind, value) VALUES (?, ?, ?)", (bioguide, kind, value))


def person_of(conn, scheme, value):
    row = conn.execute("SELECT person_id FROM person_ids WHERE scheme = ? AND value = ?", (scheme, value)).fetchone()
    return row[0] if row else None


class PeopleTests(Case):
    def test_a_state_legislator_who_shares_an_outside_id_with_a_member_is_one_person(self):
        conn = self.seeded()
        member_link(conn, "A1", "ballotpedia", "Ann Able")
        member_link(conn, "A1", "twitter", "annable")
        state_person(conn, "ocd-person/a", "Ann Able", [("ballotpedia", "Ann Able"), ("votesmart", "77")])
        state_person(conn, "ocd-person/z", "Zed Zane", [("ballotpedia", "Zed Zane")])
        result = jobs.people_job(conn)
        self.assertEqual((result["people"], result["conflicts"]), (7, 0))
        ann = person_of(conn, "bioguide", "A1")
        self.assertEqual(person_of(conn, "openstates", "ocd-person/a"), ann)
        self.assertEqual(person_of(conn, "votesmart", "77"), ann)
        self.assertIsNone(person_of(conn, "twitter", "annable"))
        offices = conn.execute("SELECT level FROM person_offices WHERE person_id = ? ORDER BY 1", (ann,)).fetchall()
        self.assertEqual([r[0] for r in offices], ["federal", "state"])

    def test_ids_never_change_and_a_second_run_adds_nothing(self):
        conn = self.seeded()
        state_person(conn, "ocd-person/a", "Ann Able", [("ballotpedia", "Ann Able")])
        jobs.people_job(conn)
        before = conn.execute("SELECT scheme, value, person_id FROM person_ids ORDER BY 1, 2").fetchall()
        result = jobs.people_job(conn)
        self.assertEqual((result["new_people"], result["new_ids"]), (0, 0))
        self.assertEqual(
            conn.execute("SELECT scheme, value, person_id FROM person_ids ORDER BY 1, 2").fetchall(), before
        )

    def test_a_new_name_replaces_the_old_one_and_the_id_stays(self):
        conn = self.seeded()
        jobs.people_job(conn)
        ann = person_of(conn, "bioguide", "A1")
        conn.execute("UPDATE members SET full_name = 'Ann Able-Baker' WHERE bioguide_id = 'A1'")
        jobs.people_job(conn)
        self.assertEqual(person_of(conn, "bioguide", "A1"), ann)
        self.assertEqual(
            conn.execute("SELECT name FROM people WHERE person_id = ?", (ann,)).fetchone()[0], "Ann Able-Baker"
        )

    def test_the_same_name_alone_never_links_two_records(self):
        conn = self.seeded()
        state_person(conn, "ocd-person/a", "Ann Able")
        jobs.people_job(conn)
        self.assertNotEqual(person_of(conn, "openstates", "ocd-person/a"), person_of(conn, "bioguide", "A1"))

    def test_ids_pointing_at_two_people_are_flagged_and_not_linked(self):
        conn = self.seeded()
        member_link(conn, "A1", "ballotpedia", "Ann Able")
        member_link(conn, "B1", "votesmart", "88")
        state_person(conn, "ocd-person/x", "Mixed Up", [("ballotpedia", "Ann Able"), ("votesmart", "88")])
        result = jobs.people_job(conn)
        self.assertEqual(result["conflicts"], 1)
        self.assertIsNone(person_of(conn, "openstates", "ocd-person/x"))
        reason = conn.execute("SELECT reason FROM person_id_conflicts").fetchone()[0]
        self.assertIn("more than one person", reason)

    def test_a_second_record_from_the_same_source_is_flagged_not_merged(self):
        conn = self.seeded()
        state_person(conn, "ocd-person/a", "Ann Able", [("ballotpedia", "Ann Able")])
        state_person(conn, "ocd-person/b", "Ann Able", [("ballotpedia", "Ann Able")], in_office=0)
        result = jobs.people_job(conn)
        self.assertEqual(result["conflicts"], 1)
        self.assertIsNone(person_of(conn, "openstates", "ocd-person/b"))

    def test_an_id_already_held_by_someone_else_stays_with_them(self):
        conn = self.seeded()
        member_link(conn, "A1", "wikidata", "Q1")
        member_link(conn, "B1", "wikidata", "Q2")
        jobs.people_job(conn)
        member_link(conn, "B1", "wikidata", "Q1")
        result = jobs.people_job(conn)
        self.assertEqual(result["conflicts"], 1)
        self.assertEqual(person_of(conn, "wikidata", "Q1"), person_of(conn, "bioguide", "A1"))

    def test_merging_moves_every_id_and_the_old_id_still_resolves(self):
        conn = self.seeded()
        state_person(conn, "ocd-person/a", "Ann Able", [("ballotpedia", "Ann Able")])
        jobs.people_job(conn)
        old, new = person_of(conn, "openstates", "ocd-person/a"), person_of(conn, "bioguide", "A1")
        jobs.merge_job(conn, old, new)
        self.assertEqual(person_of(conn, "openstates", "ocd-person/a"), new)
        self.assertEqual(person_of(conn, "ballotpedia", "Ann Able"), new)
        self.assertEqual(conn.execute("SELECT new_id FROM person_merges WHERE old_id = ?", (old,)).fetchone()[0], new)
        with self.assertRaises(ValueError):
            identity.merge_people(conn, old, new)


if __name__ == "__main__":
    unittest.main()
