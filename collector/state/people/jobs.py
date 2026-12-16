from core.db import now, upsert
from core.fetch import fetch
from core.settings import setting
from state.people import endpoints as ep
from state.people import openstates

SOURCE = "data.openstates.org"
API_SOURCE = "v3.openstates.org"
DELAY = (0.5, 1.0)
API_DELAY = (6.5, 8.0)


def save_state(conn, state, text, seen_at):
    found = openstates.people(text, state)
    rows = [openstates.person_row(r, state, seen_at) for r in found]
    ids = [r["id"] for r in rows]
    upsert(conn, "state_people", rows, ["id"])
    conn.execute(
        f"UPDATE state_people SET in_office = 0 WHERE state = ? AND chamber <> 'executive' AND id NOT IN ({', '.join('?' * len(ids))})",
        [state.upper(), *ids],
    )
    conn.execute(f"DELETE FROM state_person_links WHERE id IN ({', '.join('?' * len(ids))})", ids)
    upsert(
        conn, "state_person_links", [link for r in found for link in openstates.link_rows(r)], ["id", "kind", "value"]
    )
    conn.commit()
    return len(rows)


def save_executives(conn, state, key, seen_at):
    people, links, page, more = [], [], 1, True
    while more:
        url = ep.OPENSTATES_EXECUTIVES.format(state=state, page=page)
        found, found_links, more = openstates.executives(
            fetch(conn, API_SOURCE, url, headers={"X-API-KEY": key}, delay=API_DELAY), state, seen_at
        )
        people, links, page = people + found, links + found_links, page + 1
    if not people:
        return 0
    ids = [r["id"] for r in people]
    upsert(conn, "state_people", people, ["id"])
    conn.execute(
        f"UPDATE state_people SET in_office = 0 WHERE state = ? AND chamber = 'executive' AND id NOT IN ({', '.join('?' * len(ids))})",
        [state.upper(), *ids],
    )
    conn.execute(f"DELETE FROM state_person_links WHERE id IN ({', '.join('?' * len(ids))})", ids)
    upsert(conn, "state_person_links", links, ["id", "kind", "value"])
    conn.commit()
    return len(people)


def states_job(conn):
    seen_at, legislators, officials, missing, failed = now(), 0, 0, [], []
    for state in openstates.JURISDICTIONS:
        try:
            text = fetch(conn, SOURCE, ep.OPENSTATES_PEOPLE.format(state=state), delay=DELAY)
        except IOError as e:
            failed.append(f"{state} legislators: {str(e)[:120]}")
            continue
        legislators += save_state(conn, state, text, seen_at)
    key = setting("OPENSTATES_API_KEY")
    if key:
        for state in openstates.JURISDICTIONS:
            try:
                found = save_executives(conn, state, key, seen_at)
            except IOError as e:
                conn.rollback()
                failed.append(f"{state} officials: {str(e)[:120]}")
                continue
            officials += found
            missing += [] if found else [state]
    if failed:
        raise IOError(f"{len(failed)} of the Open States downloads failed, the rest were saved: " + "; ".join(failed))
    result = {"states": len(openstates.JURISDICTIONS), "legislators": legislators}
    if not key:
        return result | {"statewide_officials": "skipped: no OPENSTATES_API_KEY"}
    return result | {"statewide_officials": officials, "states_without_officials": missing}
