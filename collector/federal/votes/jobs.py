import gzip
import time
from datetime import date
from pathlib import Path

from core.congress import congress_for_year, session_for_year, year_for
from core.fetch import Blocked, archive, fetch
from federal.votes import endpoints as ep
from federal.votes import rollcalls

SENATE_DELAY = (8.0, 14.0)
SENATE_PER_RUN = 150
SOURCES = {"house": "clerk.house.gov", "senate": "senate.gov"}


def sync_house(conn, year, deadline):
    congress, session = congress_for_year(year), session_for_year(year)
    have = {
        r[0]
        for r in conn.execute(
            "SELECT number FROM roll_calls WHERE chamber='house' AND congress=? AND session=?", (congress, session)
        )
    }
    number, added, misses = 1, 0, 0
    while misses < 2 and time.time() < deadline:
        if number in have:
            number += 1
            continue
        url = ep.HOUSE_VOTE.format(year=year, number=number)
        xml = fetch(conn, SOURCES["house"], url, missing_ok=True)
        if not xml or not rollcalls.is_house_vote(xml):
            misses += 1
            number += 1
            continue
        misses = 0
        archive(SOURCES["house"], f"{year}_roll{number}", xml)
        rollcalls.save(conn, *rollcalls.parse_house(xml, url))
        conn.commit()
        added += 1
        number += 1
    return added


def sync_senate(conn, congress, session, deadline, limit=SENATE_PER_RUN):
    if limit <= 0:
        return 0, []
    menu = fetch(
        conn, SOURCES["senate"], ep.SENATE_VOTE_MENU.format(congress=congress, session=session), missing_ok=True
    )
    if not menu:
        return 0, []
    have = {
        r[0]
        for r in conn.execute(
            "SELECT number FROM roll_calls WHERE chamber='senate' AND congress=? AND session=?", (congress, session)
        )
    }
    added, unknown = 0, set()
    for number in rollcalls.parse_senate_menu(menu):
        if number in have:
            continue
        if added >= limit or time.time() >= deadline:
            break
        url = ep.SENATE_VOTE.format(congress=congress, session=session, number=number)
        xml = fetch(conn, SOURCES["senate"], url, delay=SENATE_DELAY)
        archive(SOURCES["senate"], f"{congress}_{session}_{number}", xml)
        _, missing = rollcalls.save(conn, *rollcalls.parse_senate(xml, url))
        unknown.update(missing)
        conn.commit()
        added += 1
    return added, sorted(unknown)


def sync_votes(conn, deadline, today=None, senate_max=SENATE_PER_RUN):
    today = today or date.today()
    congress = congress_for_year(today.year)
    first_year = year_for(congress, 1)
    result = {"house": 0, "senate": 0, "unknown_senators": []}
    for year in range(first_year, today.year + 1):
        result["house"] += sync_house(conn, year, deadline)
    for session in (1, 2):
        if year_for(congress, session) <= today.year:
            try:
                added, unknown = sync_senate(conn, congress, session, deadline, senate_max - result["senate"])
            except Blocked as e:
                result["senate_blocked"] = str(e)
                break
            result["senate"] += added
            result["unknown_senators"] += unknown
    return result


def latest_votes_job(conn, deadline, today=None):
    year = (today or date.today()).year
    result = {"house": sync_house(conn, year, deadline)}
    try:
        result["senate"], unknown = sync_senate(conn, congress_for_year(year), session_for_year(year), deadline)
        if unknown:
            result["unknown_senators"] = unknown
    except Blocked as e:
        result["senate_blocked"] = str(e)
    return result


def import_archived(conn, folder):
    result = {"house": 0, "senate": 0, "skipped": 0, "unknown_senators": set()}
    for path in sorted(Path(folder).rglob("*.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            xml = f.read()
        if rollcalls.is_house_vote(xml):
            meta = rollcalls.parse_house(xml, None)
            chamber = "house"
        elif "<roll_call_vote" in xml[:500]:
            meta = rollcalls.parse_senate(xml, None)
            chamber = "senate"
        else:
            result["skipped"] += 1
            continue
        roll, ballots = meta
        roll["source_url"] = rollcalls.source_url(roll)
        _, missing = rollcalls.save(conn, roll, ballots)
        result["unknown_senators"].update(m for m in missing if m)
        result[chamber] += 1
    conn.commit()
    result["unknown_senators"] = sorted(result["unknown_senators"])
    return result
