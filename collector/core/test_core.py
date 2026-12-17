import os
import re
import tempfile
import unittest
import uuid
from datetime import date
from pathlib import Path
from unittest import mock

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())
os.environ.pop("CONGRESS_API_KEY", None)

import psycopg

from core import db, fetch, jobs, settings
from core.db import connect
from federal.bills import billstatus
from federal.members import legislators
from testing import Case


class LockTests(Case):
    def test_second_copy_of_a_job_is_skipped(self):
        import fcntl

        conn = self.seeded()
        held = open(jobs.DATA / "votes.lock", "w")
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ran = []
        self.assertEqual(jobs.job(conn, "votes", lambda: ran.append(1)), 0)
        self.assertEqual(ran, [])
        held.close()
        jobs.job(conn, "votes", lambda: ran.append(1))
        self.assertEqual(ran, [1])


class HousekeepingTests(Case):
    def test_paused_source_is_not_requested(self):
        conn = self.seeded()
        conn.execute(
            "INSERT INTO source_state (source, paused_until, failures) VALUES ('senate.gov', '2999-01-01T00:00:00Z', 1)"
        )
        real = fetch.scraper.request
        fetch.scraper.request = lambda *a, **k: self.fail("requested a paused source")
        self.addCleanup(setattr, fetch.scraper, "request", real)
        with self.assertRaises(fetch.Blocked):
            fetch.fetch(conn, "senate.gov", "https://www.senate.gov/x", delay=(0, 0))

    def test_a_passing_server_error_is_tried_again_and_a_missing_page_is_not(self):
        conn = self.seeded()
        answers, waits = [(502, b"Bad Gateway"), (0, b"timed out"), (200, b"ok")], []
        self.addCleanup(setattr, fetch.scraper, "request", fetch.scraper.request)
        self.addCleanup(setattr, fetch.scraper, "wait", fetch.scraper.wait)
        fetch.scraper.request = lambda *a, **k: answers.pop(0)
        fetch.scraper.wait = waits.append
        self.assertEqual(fetch.fetch(conn, "example.org", "https://example.org/x", delay=(0, 0)), "ok")
        self.assertEqual(waits[1:], list(fetch.RETRY_WAITS))
        answers[:] = [(503, b"down")] * 3
        with self.assertRaises(IOError):
            fetch.fetch(conn, "example.org", "https://example.org/x", delay=(0, 0))
        self.assertEqual(answers, [])
        answers[:] = [(404, b"gone"), (200, b"never asked")]
        with self.assertRaises(IOError):
            fetch.fetch(conn, "example.org", "https://example.org/x", delay=(0, 0))
        self.assertEqual(len(answers), 1)

    def test_runs_left_running_are_marked_interrupted(self):
        conn = self.seeded()
        conn.execute("INSERT INTO crawl_runs (job, started_at) VALUES ('votes', '2026-12-09T05:00:00Z')")
        conn.execute("INSERT INTO crawl_runs (job, started_at) VALUES ('bills', '2026-12-09T05:00:00Z')")
        jobs.job(conn, "votes", lambda: "ok")
        rows = [tuple(r) for r in conn.execute("SELECT job, status FROM crawl_runs ORDER BY id")]
        self.assertEqual(rows, [("votes", "interrupted"), ("bills", "running"), ("votes", "complete")])

    def test_one_timestamp_format(self):
        self.assertEqual(
            [
                db.utc_stamp(v)
                for v in (
                    "2026-12-08",
                    "2026-12-08T10:05",
                    "2026-12-08T10:05:07Z",
                    "2026-12-08T05:05:07-05:00",
                    "",
                    None,
                )
            ],
            [
                "2026-12-08T23:59:59Z",
                "2026-12-08T10:05:00Z",
                "2026-12-08T10:05:07Z",
                "2026-12-08T10:05:07Z",
                None,
                None,
            ],
        )

    def test_schema_setup_runs_twice_and_keeps_added_columns(self):
        conn = connect(":memory:")
        self.addCleanup(conn.close)
        db.prepare(conn.pg)
        cols = {
            r[0]
            for r in conn.execute(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_name = 'ptr_filings' AND table_schema = current_schema()"
            )
        }
        self.assertTrue({"chamber", "error", "read_by"} <= cols)

    def test_views_are_rebuilt_only_when_their_sql_changes(self):
        conn = connect(":memory:")
        self.addCleanup(conn.close)
        oid = lambda: conn.execute("SELECT 'member_trade_stats'::regclass::oid::bigint").fetchone()[0]
        before = oid()
        db.prepare(conn.pg)
        self.assertEqual(oid(), before)
        conn.execute("UPDATE schema_digest SET digest = 'old'")
        db.prepare(conn.pg)
        self.assertNotEqual(oid(), before)

    def test_congress_ordinals_and_start(self):
        self.assertEqual(
            [billstatus.ordinal(n) for n in (119, 120, 121, 122, 123, 111, 112, 113)],
            ["119th", "120th", "121st", "122nd", "123rd", "111th", "112th", "113th"],
        )
        self.assertEqual(
            (legislators.congress_start(date(2026, 12, 9)), legislators.congress_start(date(2027, 2, 1))),
            ("2025-01-03", "2027-01-03"),
        )

    def test_api_key_comes_from_env_or_collector_env_file(self):
        env = Path(tempfile.mkdtemp()) / ".env"
        self.assertIsNone(settings.api_key(env))
        env.write_text("# comment\nCONGRESS_API_KEY= abc \n")
        self.assertEqual(settings.api_key(env), "abc")
        os.environ["CONGRESS_API_KEY"] = "from-env"
        self.addCleanup(os.environ.pop, "CONGRESS_API_KEY", None)
        self.assertEqual(settings.api_key(env), "from-env")


class ReaderTests(Case):
    def test_reader_can_read_but_not_write(self):
        conn = self.seeded()
        role = f"reader_{uuid.uuid4().hex[:10]}"
        db.grant_reader(conn.pg, role, "pw")
        self.addCleanup(drop_role, conn, role)
        conn.execute("CREATE TABLE made_later (x BIGINT)")
        conn.commit()
        conn.pg.execute(f"SET ROLE {role}")
        self.assertGreater(conn.execute("SELECT COUNT(*) FROM members").fetchone()[0], 0)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM made_later").fetchone()[0], 0)
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            conn.execute("DELETE FROM members")
        conn.rollback()


def drop_role(conn, role):
    conn.rollback()
    conn.pg.execute("RESET ROLE")
    conn.pg.execute(f"DROP OWNED BY {role}")
    conn.pg.execute(f"DROP ROLE {role}")
    conn.commit()


class LayoutTests(unittest.TestCase):
    def subject_folders(self):
        nested = {
            str(path.parent.relative_to(settings.COLLECTOR))
            for level in ("federal", "state")
            for path in (settings.COLLECTOR / level).glob("*/jobs.py")
        }
        return nested | {"people"}

    def test_core_imports_no_subject(self):
        for path in (settings.COLLECTOR / "core").glob("*.py"):
            if path.name.startswith("test_"):
                continue
            imported = set(re.findall(r"(?m)^(?:from|import) (\w+)", path.read_text()))
            self.assertFalse(imported & {"federal", "state", "people", "health"}, path.name)

    def test_every_subject_has_its_files(self):
        for topic in set(db.TOPICS) - {"core"}:
            folder = settings.COLLECTOR / topic
            for name in ("__init__.py", "jobs.py", "schema.sql"):
                self.assertTrue((folder / name).exists(), f"{topic}/{name}")
            fetches = any("core.fetch import" in p.read_text() for p in folder.glob("*.py"))
            self.assertEqual((folder / "endpoints.py").exists(), fetches, f"{topic}/endpoints.py")

    def test_every_subject_folder_is_a_topic(self):
        self.assertEqual(self.subject_folders(), set(db.TOPICS) - {"core"})

    def test_federal_and_state_code_stay_apart(self):
        for level, other in (("federal", "state"), ("state", "federal")):
            for path in (settings.COLLECTOR / level).rglob("*.py"):
                imported = set(re.findall(r"(?m)^(?:from|import) (\w+)", path.read_text()))
                self.assertNotIn(other, imported, str(path.relative_to(settings.COLLECTOR)))

    def test_people_reads_tables_and_never_imports_federal_or_state_code(self):
        for path in (settings.COLLECTOR / "people").glob("*.py"):
            imported = set(re.findall(r"(?m)^(?:from|import) (\w+)", path.read_text()))
            self.assertFalse(imported & {"federal", "state"}, path.name)

    def test_a_missing_topic_folder_stops_setup(self):
        with mock.patch.object(db, "TOPICS", db.TOPICS + ("federal/nowhere",)):
            with self.assertRaises(FileNotFoundError):
                db.sql_files("schema.sql")


if __name__ == "__main__":
    unittest.main()
