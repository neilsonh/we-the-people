from datetime import date

from core.db import now, upsert
from core.fetch import fetch
from state.people import endpoints as ep
from state.people import openstates

SOURCE = "github-openstates"


def roster(conn, state):
    return {
        tuple(r)
        for r in conn.execute(
            "SELECT id, chamber, district, party FROM state_people"
            " WHERE state = ? AND in_office = 1 AND chamber <> 'executive'",
            (state.upper(),),
        ).fetchall()
    }


def save_state(conn, state, records, seen_at, today):
    rows, links = openstates.people(records, state, seen_at, today)
    before = roster(conn, state)
    ids = [r["id"] for r in rows]
    marks = ", ".join("?" * len(ids))
    upsert(conn, "state_people", rows, ["id"])
    conn.execute(
        f"UPDATE state_people SET in_office = 0 WHERE state = ? AND id NOT IN ({marks})", [state.upper(), *ids]
    )
    conn.execute(f"DELETE FROM state_person_links WHERE id IN ({marks})", ids)
    upsert(conn, "state_person_links", links, ["id", "kind", "value"])
    if before and roster(conn, state) != before:
        upsert(conn, "state_rosters", [{"state": state.upper(), "changed_on": today}], ["state"])
    conn.commit()
    officials = sum(r["chamber"] == "executive" for r in rows)
    return len(rows) - officials, officials


def states_job(conn, today=None):
    today = (today or date.today()).isoformat()
    seen_at, legislators, officials, failed = now(), 0, 0, []
    found = openstates.read_archive(fetch(conn, SOURCE, ep.OPENSTATES_ARCHIVE, raw=True))
    for state in openstates.JURISDICTIONS:
        try:
            saved = save_state(conn, state, found.get(state, []), seen_at, today)
        except (ValueError, KeyError) as e:
            conn.rollback()
            failed.append(f"{state}: {str(e)[:120]}")
            continue
        legislators, officials = legislators + saved[0], officials + saved[1]
    if failed:
        raise IOError(f"{len(failed)} states could not be read, the rest were saved: " + "; ".join(failed))
    return {
        "states": len(openstates.JURISDICTIONS),
        "legislators": legislators,
        "statewide_officials": officials,
    }
