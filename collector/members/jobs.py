from core.fetch import fetch
from members import endpoints as ep
from members import legislators

SOURCES = {"members": "github-unitedstates"}


def sync_members(conn, with_history=False):
    current = fetch(conn, SOURCES["members"], ep.LEGISLATORS_CURRENT)
    historical = fetch(conn, SOURCES["members"], ep.LEGISLATORS_HISTORICAL) if with_history else None
    count = legislators.save_members(conn, current, historical)
    links = legislators.save_links(conn, current, fetch(conn, SOURCES["members"], ep.LEGISLATORS_SOCIAL))
    committees = legislators.save_committees(
        conn, fetch(conn, SOURCES["members"], ep.COMMITTEES), fetch(conn, SOURCES["members"], ep.COMMITTEE_MEMBERSHIP)
    )
    conn.commit()
    return {"members": count, "links": links, "committees": committees[0], "committee_seats": committees[1]}
