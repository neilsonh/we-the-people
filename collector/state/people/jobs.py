from datetime import date

from core.db import now, upsert
from core.fetch import fetch
from state.people import committees, openstates
from state.people import endpoints as ep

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


def seats(conn, state):
    return {
        tuple(r)
        for r in conn.execute(
            "SELECT m.committee_id, m.person_id, m.name, m.role FROM state_committee_members m"
            " JOIN state_committees c ON c.id = m.committee_id WHERE c.state = ? AND c.active = 1",
            (state.upper(),),
        ).fetchall()
    }


def save_committees(conn, state, records, seen_at, today):
    rows, links = committees.committees(records, state, seen_at)
    ids = [r["id"] for r in rows]
    marks = ", ".join("?" * len(ids))
    before = seats(conn, state)
    upsert(conn, "state_committees", rows, ["id"])
    conn.execute(
        f"UPDATE state_committees SET active = 0 WHERE state = ? AND id NOT IN ({marks})", [state.upper(), *ids]
    )
    conn.execute(f"DELETE FROM state_committee_members WHERE committee_id IN ({marks})", ids)
    upsert(conn, "state_committee_members", links, ["committee_id", "position"])
    if before and seats(conn, state) != before:
        upsert(conn, "state_rosters", [{"state": state.upper(), "committees_changed_on": today}], ["state"])
    conn.commit()
    return len(rows), len(links)


def each_state(conn, save, records, seen_at, today, failed):
    totals = [0, 0]
    for state in openstates.JURISDICTIONS:
        try:
            saved = save(conn, state, records.get(state, []), seen_at, today)
        except (ValueError, KeyError) as e:
            conn.rollback()
            failed.append(f"{state}: {str(e)[:120]}")
            continue
        totals = [a + b for a, b in zip(totals, saved, strict=True)]
    return totals


def states_job(conn, today=None):
    today = (today or date.today()).isoformat()
    seen_at, failed = now(), []
    people, panels = openstates.read_archive(fetch(conn, SOURCE, ep.OPENSTATES_ARCHIVE, raw=True))
    legislators, officials = each_state(conn, save_state, people, seen_at, today, failed)
    count, places = each_state(conn, save_committees, panels, seen_at, today, failed)
    if failed:
        raise IOError(f"{len(failed)} state lists could not be read, the rest were saved: " + "; ".join(failed))
    return {
        "states": len(openstates.JURISDICTIONS),
        "legislators": legislators,
        "statewide_officials": officials,
        "committees": count,
        "committee_seats": places,
    }
