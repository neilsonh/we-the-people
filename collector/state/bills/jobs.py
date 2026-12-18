import time
import zipfile
from datetime import date, timedelta

from core.db import upsert
from core.fetch import Blocked, fetch
from core.settings import setting
from state.bills import endpoints as ep
from state.bills import openstates
from state.people.openstates import JURISDICTIONS

API, FILES = "v3.openstates.org", "data.openstates.org"
API_DELAY = (6.5, 8.0)
RECENT_DAYS = 730
BY_BILL = ("state_bill_sponsors", "state_bill_actions", "state_bill_versions")


def list_sessions(conn, key):
    failed = []
    for state in JURISDICTIONS:
        try:
            text = fetch(
                conn, API, ep.OPENSTATES_SESSIONS.format(state=state), headers={"X-API-KEY": key}, delay=API_DELAY
            )
            upsert(conn, "state_sessions", openstates.session_rows(text, state), ["state", "identifier"])
            conn.commit()
        except Blocked:
            raise
        except (IOError, ValueError, KeyError, zipfile.BadZipFile) as e:
            conn.rollback()
            failed.append(f"{state} sessions: {str(e)[:120]}")
    return failed


def waiting(conn, today):
    since = (date.fromisoformat(today) - timedelta(days=RECENT_DAYS)).isoformat()
    return conn.execute(
        "SELECT state, identifier, file_url, file_updated_at FROM state_sessions"
        " WHERE file_url IS NOT NULL AND end_date >= ? AND loaded_updated_at IS DISTINCT FROM file_updated_at"
        " ORDER BY loaded_updated_at IS NOT NULL, end_date DESC, state",
        (since,),
    ).fetchall()


def copy(conn, table, rows):
    rows = iter(rows)
    first = next(rows, None)
    if first is None:
        return
    columns = list(first)
    with conn.pg.cursor().copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as out:
        out.write_row([first[c] for c in columns])
        for row in rows:
            out.write_row([row[c] for c in columns])


def save_session(conn, state, identifier, data, stamp):
    tables = openstates.Tables(data)
    found = openstates.session(tables, state, identifier)
    where = (state.upper(), identifier)
    conn.execute(
        "DELETE FROM state_vote_people WHERE vote_no IN (SELECT vote_no FROM state_votes WHERE state = ? AND session = ?)",
        where,
    )
    conn.execute("DELETE FROM state_votes WHERE state = ? AND session = ?", where)
    for table in BY_BILL:
        conn.execute(
            f"DELETE FROM {table} WHERE bill_id IN (SELECT id FROM state_bills WHERE state = ? AND session = ?)", where
        )
    conn.execute("DELETE FROM state_bills WHERE state = ? AND session = ?", where)
    for table, rows in found.items():
        copy(conn, table, rows)
    numbers = dict(
        conn.execute("SELECT id, vote_no FROM state_votes WHERE state = ? AND session = ?", where).fetchall()
    )
    copy(conn, "state_vote_people", openstates.vote_people(tables, numbers))
    conn.execute("UPDATE state_sessions SET loaded_updated_at = ? WHERE state = ? AND identifier = ?", (stamp, *where))
    conn.commit()
    return len(found["state_bills"]), len(found["state_votes"])


def state_bills_job(conn, deadline, today=None):
    key = setting("OPENSTATES_API_KEY")
    if not key:
        raise IOError("set OPENSTATES_API_KEY in collector/.env (free, from open.pluralpolicy.com/accounts/profile)")
    today = (today or date.today()).isoformat()
    failed = list_sessions(conn, key)
    queue = waiting(conn, today)
    loaded, bills, votes = 0, 0, 0
    for state, identifier, url, stamp in queue:
        if time.time() > deadline:
            break
        try:
            saved = save_session(conn, state, identifier, fetch(conn, FILES, url, raw=True), stamp)
        except Blocked:
            raise
        except (IOError, ValueError, KeyError, zipfile.BadZipFile) as e:
            conn.rollback()
            failed.append(f"{state} {identifier}: {str(e)[:120]}")
            continue
        loaded, bills, votes = loaded + 1, bills + saved[0], votes + saved[1]
    if loaded:
        conn.execute("REFRESH MATERIALIZED VIEW state_scorecard")
        conn.commit()
    result = {"sessions_loaded": loaded, "sessions_waiting": len(waiting(conn, today)), "bills": bills, "votes": votes}
    if failed:
        raise IOError(f"{len(failed)} could not be read, the rest were saved ({result}): " + "; ".join(failed))
    return result
