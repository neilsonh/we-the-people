from core.db import now, upsert
from core.fetch import fetch
from states import endpoints as ep
from states import openstates

SOURCE = "data.openstates.org"
DELAY = (0.5, 1.0)


def save_state(conn, state, text, seen_at):
    found = openstates.people(text, state)
    rows = [openstates.person_row(r, state, seen_at) for r in found]
    ids = [r["id"] for r in rows]
    upsert(conn, "state_people", rows, ["id"])
    conn.execute(
        f"UPDATE state_people SET in_office = 0 WHERE state = ? AND id NOT IN ({', '.join('?' * len(ids))})",
        [state.upper(), *ids],
    )
    conn.execute(f"DELETE FROM state_person_links WHERE id IN ({', '.join('?' * len(ids))})", ids)
    upsert(
        conn, "state_person_links", [link for r in found for link in openstates.link_rows(r)], ["id", "kind", "value"]
    )
    conn.commit()
    return len(rows)


def states_job(conn):
    seen_at, result = now(), {}
    for state in openstates.JURISDICTIONS:
        text = fetch(conn, SOURCE, ep.OPENSTATES_PEOPLE.format(state=state), delay=DELAY)
        result[state] = save_state(conn, state, text, seen_at)
    return {"states": len(result), "legislators": sum(result.values())}
