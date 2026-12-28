import csv
import io
import json
import os
import tempfile
import time
import unittest
import zipfile
from datetime import date
from unittest import mock

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from state.bills import jobs, utah
from testing import Case

TODAY = date(2026, 12, 17)
HOUSE, SENATE, GOVERNOR = "ocd-organization/h", "ocd-organization/s", "ocd-organization/g"
ORGANIZATIONS = [
    {"id": HOUSE, "classification": "lower"},
    {"id": SENATE, "classification": "upper"},
    {"id": GOVERNOR, "classification": "executive"},
    {"id": "ocd-organization/c", "classification": "committee"},
]
BILLS = [
    {
        "id": "ocd-bill/1",
        "identifier": "HB 1",
        "title": " relative to town moderators. ",
        "classification": "['bill']",
        "subject": "['Elections', 'Towns']",
        "organization_classification": "lower",
    },
    {
        "id": "ocd-bill/2",
        "identifier": "SR 4",
        "title": "honoring the state fair.",
        "classification": "['resolution']",
        "subject": "[]",
        "organization_classification": "upper",
    },
]
ACTIONS = [
    ("ocd-bill/1", "2", SENATE, "Ought to Pass: Motion Adopted", "2026-03-01", "['passage']"),
    (
        "ocd-bill/1",
        "0",
        HOUSE,
        "Introduced and referred to Election Law",
        "2026-01-07",
        "['introduction', 'referral-committee']",
    ),
    ("ocd-bill/1", "1", HOUSE, "Ought to Pass: Motion Adopted", "2026-02-05", "['passage']"),
    ("ocd-bill/1", "3", GOVERNOR, "Signed by Governor", "2026-03-10T00:00:00+00:00", "['executive-signature']"),
    ("ocd-bill/9", "0", HOUSE, "Introduced", "2026-01-07", "[]"),
]
SPONSORS = [
    ("ocd-bill/1", "Ann Able", "ocd-person/1", "True", "primary"),
    ("ocd-bill/1", "Bo Baker", "", "False", "cosponsor"),
]
VOTES = [
    ("ocd-vote/1", "OTP", "2026-02-05T10:00:00-05:00", "pass", HOUSE, "ocd-bill/1"),
    ("ocd-vote/2", "Table", "2026-02-06", "fail", SENATE, "ocd-bill/9"),
]
COUNTS = [
    ("ocd-vote/1", "yes", "2"),
    ("ocd-vote/1", "no", "1"),
    ("ocd-vote/1", "absent", "1"),
    ("ocd-vote/1", "excused", "1"),
]
VOTERS = [
    ("ocd-vote/1", "yes", "Ann Able", "ocd-person/1"),
    ("ocd-vote/1", "no", "Bo Baker", ""),
    ("ocd-vote/7", "yes", "Cy Cole", "ocd-person/3"),
]


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def session_file(bills=BILLS, actions=ACTIONS, without=(), folder="NH/2026"):
    tables = {
        "organizations": ORGANIZATIONS,
        "bills": bills,
        "bill_actions": [
            {
                "bill_id": b,
                "order": o,
                "organization_id": org,
                "description": text,
                "date": day,
                "classification": kinds,
            }
            for b, o, org, text, day, kinds in actions
        ],
        "bill_sponsorships": [
            {"bill_id": b, "name": name, "person_id": person, "primary": primary, "classification": kind}
            for b, name, person, primary, kind in SPONSORS
        ],
        "bill_abstracts": [
            {"bill_id": "ocd-bill/1", "abstract": " Lets towns pick a 3-year term. ", "note": "summary"},
            {"bill_id": "ocd-bill/1", "abstract": "A second one", "note": "digest"},
        ],
        "bill_related_bills": [{"bill_id": "ocd-bill/1", "identifier": "SB 9"}],
        "bill_sources": [{"bill_id": "ocd-bill/1", "url": "https://gc.nh.gov/bill?id=1"}],
        "bill_versions": [{"id": "v1", "bill_id": "ocd-bill/1", "note": "Introduced", "date": ""}],
        "bill_version_links": [
            {"version_id": "v1", "media_type": "application/pdf", "url": "https://gc.nh.gov/1.pdf"},
            {"version_id": "v1", "media_type": "text/html", "url": "https://gc.nh.gov/1.html"},
        ],
        "bill_documents": [{"id": "d1", "bill_id": "ocd-bill/1", "note": "Fiscal Note", "date": "2026-01-20"}],
        "bill_document_links": [
            {"document_id": "d1", "media_type": "application/pdf", "url": "https://gc.nh.gov/fn.pdf"}
        ],
        "votes": [
            {
                "id": i,
                "motion_text": motion,
                "start_date": day,
                "result": result,
                "organization_id": org,
                "bill_id": bill,
            }
            for i, motion, day, result, org, bill in VOTES
        ],
        "vote_counts": [{"vote_event_id": v, "option": option, "value": value} for v, option, value in COUNTS],
        "vote_sources": [{"vote_event_id": "ocd-vote/1", "url": "https://gc.nh.gov/rollcall/1"}],
        "vote_people": [
            {"vote_event_id": v, "option": option, "voter_name": name, "voter_id": person}
            for v, option, name, person in VOTERS
        ],
    }
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as files:
        files.writestr("README", "Open States Data Export")
        for name, rows in tables.items():
            if name not in without:
                files.writestr(f"{folder}/{folder.replace('/', '_')}_{name}.csv", table(rows))
    return data.getvalue()


def sessions(updated="2026-12-17T23:10:00+00:00"):
    return json.dumps(
        {
            "legislative_sessions": [
                {
                    "identifier": "2019",
                    "name": "2019 Regular Session",
                    "start_date": "2019-01-02",
                    "end_date": "2019-06-30",
                    "downloads": [
                        {
                            "data_type": "csv",
                            "url": "https://data.openstates.org/csv/latest/NH_2019.zip",
                            "updated_at": "2020-01-01",
                        }
                    ],
                },
                {
                    "identifier": "2026",
                    "name": "2026 Regular Session",
                    "classification": "primary",
                    "start_date": "2026-01-08",
                    "end_date": "2026-06-30",
                    "downloads": [
                        {
                            "data_type": "csv",
                            "url": "https://data.openstates.org/csv/latest/NH_2026.zip",
                            "updated_at": updated,
                        }
                    ],
                },
                {
                    "identifier": "2027",
                    "name": "2027 Regular Session",
                    "start_date": "2027-01-06",
                    "end_date": "2027-06-30",
                },
            ]
        }
    )


def one(conn, sql, params=()):
    return dict(conn.execute(sql, params).fetchone())


class SessionFileTests(Case):
    def load(self, data=None, state="nh", identifier="2026"):
        conn = self.seeded()
        jobs.save_session(conn, state, identifier, data or session_file(), "stamp")
        return conn

    def test_a_bill_loads_with_its_dates_from_its_own_actions(self):
        conn = self.load()
        bill = one(conn, "SELECT * FROM state_bills WHERE id='ocd-bill/1'")
        self.assertEqual((bill["state"], bill["session"], bill["identifier"]), ("NH", "2026", "HB 1"))
        self.assertEqual(bill["title"], "relative to town moderators.")
        self.assertEqual((bill["chamber"], bill["kind"], bill["subjects"]), ("lower", "bill", "Elections; Towns"))
        self.assertEqual((bill["first_action_date"], bill["latest_action_date"]), ("2026-01-07", "2026-03-10"))
        self.assertEqual(bill["latest_action"], "Signed by Governor")
        self.assertEqual((bill["passed_lower_date"], bill["passed_upper_date"]), ("2026-02-05", "2026-03-01"))
        self.assertEqual(
            (bill["signed_date"], bill["vetoed_date"], bill["became_law_date"]), ("2026-03-10", None, None)
        )
        self.assertEqual(bill["url"], "https://gc.nh.gov/bill?id=1")

    def test_the_states_own_summary_is_kept_with_what_the_state_calls_it(self):
        bill = one(self.load(), "SELECT abstract, abstract_note FROM state_bills WHERE id='ocd-bill/1'")
        self.assertEqual((bill["abstract"], bill["abstract_note"]), ("Lets towns pick a 3-year term.", "summary"))

    def test_a_session_name_with_an_underscore_still_reads(self):
        conn = self.load(session_file(folder="GA/2025_26"), "ga", "2025_26")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_bill_actions").fetchone()[0], 4)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_vote_people").fetchone()[0], 2)

    def test_a_vote_id_reused_in_another_session_keeps_both_votes(self):
        conn = self.load()
        other = [dict(BILLS[0], id="ocd-bill/50")]
        jobs.save_session(conn, "nh", "2025", session_file(bills=other, actions=ACTIONS[4:]), "stamp")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_votes WHERE id='ocd-vote/1'").fetchone()[0], 2)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_vote_people").fetchone()[0], 4)

    def test_a_bill_with_no_actions_claims_no_dates(self):
        bill = one(self.load(), "SELECT * FROM state_bills WHERE id='ocd-bill/2'")
        self.assertEqual(
            (bill["kind"], bill["subjects"], bill["first_action_date"], bill["passed_upper_date"]),
            ("resolution", None, None, None),
        )

    def test_actions_keep_the_states_order_and_chamber(self):
        rows = (
            self.load()
            .execute("SELECT seq, chamber, action_date, classification FROM state_bill_actions ORDER BY seq")
            .fetchall()
        )
        self.assertEqual([tuple(r) for r in rows][0], (0, "lower", "2026-01-07", "introduction,referral-committee"))
        self.assertEqual([r[1] for r in rows], ["lower", "lower", "upper", None])

    def test_sponsors_keep_their_link_only_when_the_source_gives_one(self):
        rows = (
            self.load().execute("SELECT name, person_id, is_primary FROM state_bill_sponsors ORDER BY seq").fetchall()
        )
        self.assertEqual([tuple(r) for r in rows], [("Ann Able", "ocd-person/1", 1), ("Bo Baker", None, 0)])

    def test_text_and_documents_prefer_a_web_page_over_a_pdf(self):
        rows = (
            self.load()
            .execute("SELECT kind, note, version_date, url FROM state_bill_versions ORDER BY kind DESC")
            .fetchall()
        )
        self.assertEqual(
            [tuple(r) for r in rows],
            [
                ("version", "Introduced", None, "https://gc.nh.gov/1.html"),
                ("document", "Fiscal Note", "2026-01-20", "https://gc.nh.gov/fn.pdf"),
            ],
        )

    def test_a_vote_keeps_the_states_tally_and_each_persons_vote(self):
        conn = self.load()
        vote = one(conn, "SELECT * FROM state_votes WHERE id='ocd-vote/1'")
        self.assertEqual(
            (vote["bill_id"], vote["chamber"], vote["vote_date"], vote["result"]),
            ("ocd-bill/1", "lower", "2026-02-05", "pass"),
        )
        self.assertEqual(
            (vote["yes"], vote["no"], vote["other"], vote["url"]), (2, 1, 2, "https://gc.nh.gov/rollcall/1")
        )
        people = conn.execute("SELECT name, person_id, option FROM state_vote_people ORDER BY seq").fetchall()
        self.assertEqual([tuple(r) for r in people], [("Ann Able", "ocd-person/1", "yes"), ("Bo Baker", None, "no")])

    def test_a_vote_on_a_bill_outside_the_file_has_no_bill_and_no_tally(self):
        vote = one(self.load(), "SELECT * FROM state_votes WHERE id='ocd-vote/2'")
        self.assertEqual((vote["bill_id"], vote["yes"], vote["chamber"]), (None, None, "upper"))

    def test_rows_for_bills_or_votes_outside_the_file_are_left_out(self):
        conn = self.load()
        self.assertEqual(
            conn.execute("SELECT COUNT(*) FROM state_bill_actions WHERE bill_id='ocd-bill/9'").fetchone()[0], 0
        )
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_vote_people WHERE name='Cy Cole'").fetchone()[0], 0)

    def test_loading_a_session_again_replaces_it_and_leaves_other_sessions(self):
        conn = self.load()
        other = [dict(BILLS[0], id="ocd-bill/50")]
        jobs.save_session(
            conn,
            "nh",
            "2025",
            session_file(bills=other, actions=ACTIONS[4:], without=("votes", "vote_people")),
            "stamp",
        )
        jobs.save_session(conn, "nh", "2026", session_file(bills=BILLS[:1]), "stamp")
        self.assertEqual(
            [tuple(r) for r in conn.execute("SELECT id, session FROM state_bills ORDER BY id")],
            [("ocd-bill/1", "2026"), ("ocd-bill/50", "2025")],
        )
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_bill_actions").fetchone()[0], 4)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_vote_people").fetchone()[0], 2)

    def test_a_file_with_no_votes_still_loads(self):
        conn = self.load(session_file(without=("votes", "vote_counts", "vote_sources", "vote_people")))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_bills").fetchone()[0], 2)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_votes").fetchone()[0], 0)

    def test_a_file_with_no_bills_table_is_refused_and_keeps_what_was_there(self):
        conn = self.load()
        with self.assertRaises(ValueError):
            jobs.save_session(conn, "nh", "2026", session_file(without=("bills",)), "stamp")
        conn.rollback()
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_bills").fetchone()[0], 2)


class StateBillsJobTests(Case):
    def run_job(self, conn, pages, deadline=None):
        calls = []

        def fake(conn, source, url, **kwargs):
            calls.append(url)
            if "v3.openstates.org" in url:
                state = url.split("/jurisdictions/")[1].split("?")[0]
                if isinstance(pages.get(state), Exception):
                    raise pages[state]
                return pages.get(state, json.dumps({"legislative_sessions": []}))
            return pages[url]

        with mock.patch.object(jobs, "fetch", fake), mock.patch.object(jobs, "setting", lambda name: "key"):
            try:
                result = jobs.state_bills_job(conn, deadline or time.time() + 60, TODAY)
            except IOError as e:
                result = e
        return result, [u for u in calls if "data.openstates.org" in u]

    def test_only_recent_sessions_with_a_file_are_loaded(self):
        conn = self.seeded()
        result, files = self.run_job(
            conn, {"nh": sessions(), "https://data.openstates.org/csv/latest/NH_2026.zip": session_file()}
        )
        self.assertEqual(files, ["https://data.openstates.org/csv/latest/NH_2026.zip"])
        self.assertEqual(result, {"sessions_loaded": 1, "sessions_waiting": 0, "bills": 2, "votes": 2})
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_sessions WHERE state='NH'").fetchone()[0], 3)

    def test_each_load_recounts_what_every_legislator_sponsored(self):
        conn = self.seeded()
        self.run_job(conn, {"nh": sessions(), "https://data.openstates.org/csv/latest/NH_2026.zip": session_file()})
        rows = conn.execute("SELECT person_id, led, joined, laws FROM state_scorecard").fetchall()
        self.assertEqual([tuple(r) for r in rows], [("ocd-person/1", 1, 0, 1)])

    def test_a_session_is_read_again_only_when_its_file_changes(self):
        conn = self.seeded()
        url = "https://data.openstates.org/csv/latest/NH_2026.zip"
        self.run_job(conn, {"nh": sessions(), url: session_file()})
        self.assertEqual(self.run_job(conn, {"nh": sessions(), url: session_file()})[1], [])
        result, files = self.run_job(
            conn, {"nh": sessions("2026-12-18T23:10:00+00:00"), url: session_file(bills=BILLS[:1])}
        )
        self.assertEqual(files, [url])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_bills").fetchone()[0], 1)

    def test_one_bad_state_or_file_is_reported_and_the_rest_still_load(self):
        conn = self.seeded()
        url = "https://data.openstates.org/csv/latest/NH_2026.zip"
        vt = sessions().replace("NH_", "VT_")
        result, files = self.run_job(
            conn,
            {
                "nh": sessions(),
                url: session_file(),
                "vt": vt,
                "ut": IOError("HTTP 500"),
                "https://data.openstates.org/csv/latest/VT_2026.zip": b"not a zip",
            },
        )
        self.assertIsInstance(result, IOError)
        self.assertIn("ut sessions", str(result))
        self.assertIn("VT 2026", str(result))
        self.assertEqual([r[0] for r in conn.execute("SELECT DISTINCT state FROM state_bills")], ["NH"])
        self.assertEqual(
            conn.execute(
                "SELECT loaded_updated_at FROM state_sessions WHERE state='VT' AND identifier='2026'"
            ).fetchone()[0],
            None,
        )

    def test_out_of_time_leaves_the_rest_waiting_for_the_next_run(self):
        conn = self.seeded()
        result, files = self.run_job(conn, {"nh": sessions()}, deadline=time.time() - 1)
        self.assertEqual((files, result["sessions_loaded"], result["sessions_waiting"]), ([], 0, 1))

    def test_no_key_says_how_to_get_one(self):
        with mock.patch.object(jobs, "setting", lambda name: None):
            with self.assertRaises(IOError):
                jobs.state_bills_job(self.seeded(), time.time() + 60, TODAY)


UTAH_PAGE = "https://le.utah.gov/~2026/bills/static/HB0101.html"
UTAH_FILE = "https://le.utah.gov/data/2026GS/HB0101.json"


def utah_bill(**changed):
    return json.dumps(
        {
            "sessionID": "2026GS",
            "billNumber": "HB0101",
            "billNumberLong": "HB0101S01",
            "generalProvisions": "This bill addresses background checks.",
            "highlightedProvisions": "This bill:<hr><ltbullet>defines terms;<hr><ltbullet>requires:<hr><ltbullet1>a form &amp; fee; and<hr><ltbullet>makes changes.",
        }
        | changed
    )


class UtahDescriptionTests(unittest.TestCase):
    def test_the_bills_own_description_is_kept_word_for_word_with_its_list(self):
        self.assertEqual(
            utah.description(utah_bill(), "2026GS", "HB0101"),
            {
                "general": "This bill addresses background checks.",
                "highlights": "This bill:\n- defines terms;\n- requires:\n  - a form & fee; and\n- makes changes.",
                "version": "HB0101S01",
            },
        )

    def test_regular_and_special_sessions_have_their_own_addresses(self):
        self.assertEqual(utah.address(UTAH_PAGE), ("2026GS", "HB0101", UTAH_FILE))
        self.assertEqual(utah.address("https://le.utah.gov/~2025S1/bills/static/HB1001.html")[0], "2025S1")

    def test_anything_unexpected_is_refused_rather_than_guessed(self):
        for text in (
            utah_bill(billNumber="HB0102"),
            utah_bill(sessionID="2025GS"),
            utah_bill(highlightedProvisions="<table>odd"),
            json.dumps({"sessionID": "2026GS", "billNumber": "HB0101"}),
            "[]",
        ):
            with self.assertRaises(utah.Unreadable):
                utah.description(text, "2026GS", "HB0101")
        with self.assertRaises(utah.Unreadable):
            utah.address("https://le.utah.gov/other.html")


class DescriptionsJobTests(Case):
    def with_bills(self, *numbers):
        conn = self.seeded()
        for n in numbers:
            conn.execute(
                "INSERT INTO state_bills (id, state, session, identifier, title, latest_action_date, url)"
                " VALUES (?, 'UT', '2026', ?, 'A bill', '2026-02-01', ?)",
                (f"ocd-bill/{n}", f"HB {n}", f"https://le.utah.gov/~2026/bills/static/HB0{n}.html"),
            )
        conn.commit()
        return conn

    def run_job(self, conn, answer, deadline=None):
        calls = []

        def fake(conn, source, url, **kwargs):
            calls.append(url)
            if isinstance(answer, Exception):
                raise answer
            return answer

        with mock.patch.object(jobs, "fetch", fake), mock.patch.object(jobs.time, "sleep"):
            try:
                return jobs.descriptions_job(conn, deadline or time.time() + 60), calls
            except IOError as e:
                return e, calls

    def test_a_bill_is_read_once_and_again_only_after_it_moves(self):
        conn = self.with_bills(101)
        result, calls = self.run_job(conn, utah_bill())
        self.assertEqual((result, calls), ({"read": 1, "without_a_description": 0, "waiting": 0}, [UTAH_FILE]))
        self.assertEqual(self.run_job(conn, utah_bill())[1], [])
        conn.execute("INSERT INTO state_bill_actions (bill_id, seq, text) VALUES ('ocd-bill/101', 0, 'Substituted')")
        self.assertEqual(self.run_job(conn, utah_bill(generalProvisions="Now it differs."))[1], [UTAH_FILE])
        self.assertEqual(one(conn, "SELECT general FROM state_bill_descriptions")["general"], "Now it differs.")

    def test_text_that_can_no_longer_be_read_replaces_the_old_description(self):
        conn = self.with_bills(101)
        self.run_job(conn, utah_bill())
        conn.execute("UPDATE state_bills SET latest_action_date = '2026-02-02'")
        for answer in (utah_bill(generalProvisions="<table>"), None):
            conn.execute("UPDATE state_bill_descriptions SET seen = ''")
            result, _ = self.run_job(conn, answer)
            row = one(conn, "SELECT general, highlights, problem FROM state_bill_descriptions")
            self.assertEqual((result["without_a_description"], row["general"], row["highlights"]), (1, None, None))
            self.assertTrue(row["problem"])

    def test_an_outage_keeps_what_is_stored_and_stops_after_a_few_tries(self):
        conn = self.with_bills(*range(101, 110))
        for answer in (IOError("HTTP 500"), "<html>down for maintenance</html>"):
            result, calls = self.run_job(conn, answer)
            self.assertIsInstance(result, IOError)
            self.assertEqual(len(calls), jobs.UTAH_FAILURES)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM state_bill_descriptions").fetchone()[0], 0)

    def test_out_of_time_leaves_the_rest_waiting(self):
        result, calls = self.run_job(self.with_bills(101, 102), utah_bill(), deadline=time.time() - 1)
        self.assertEqual((calls, result["waiting"]), ([], 2))


if __name__ == "__main__":
    unittest.main()
