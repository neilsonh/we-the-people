from core.fetch import Blocked, fetch
from core.settings import api_key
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
    result = {"members": count, "links": links, "committees": committees[0], "committee_seats": committees[1]}
    if historical:
        result["seat_history"] = legislators.save_seat_history(conn, current, historical)
        conn.commit()
    key = api_key()
    if key:
        try:
            result["official_photos"] = sync_official_photos(conn, key)
        except (Blocked, IOError, ValueError) as e:
            conn.rollback()
            result["official_photos"] = {"failed": str(e)[:200]}
    return result


def sync_official_photos(conn, key):
    photos, offset, more = {}, 0, True
    while more:
        url = ep.CONGRESS_MEMBERS.format(offset=offset)
        found, more = legislators.official_photos(fetch(conn, "api.congress.gov", url, headers={"X-Api-Key": key}))
        photos |= found
        offset += 250
    saved = legislators.save_official_photos(conn, photos)
    conn.commit()
    return saved
