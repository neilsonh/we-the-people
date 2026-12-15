import gzip
import time
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import bills
import congress_api
import endpoints as ep
import members
import trades
import votes
from db import DATA, now, utc_stamp
from fetch import Blocked, archive, fetch

from house_disclosures import parse

SENATE_DELAY = (8.0, 14.0)
SENATE_PER_RUN = 150
SOURCES = {
    "members": "github-unitedstates",
    "house": "clerk.house.gov",
    "senate": "senate.gov",
    "govinfo": "govinfo.gov",
    "api": "api.congress.gov",
    "disclosures": "disclosures-clerk.house.gov",
}


def sync_members(conn, with_history=False):
    current = fetch(conn, SOURCES["members"], ep.LEGISLATORS_CURRENT)
    historical = fetch(conn, SOURCES["members"], ep.LEGISLATORS_HISTORICAL) if with_history else None
    count = members.save_members(conn, current, historical)
    links = members.save_links(conn, current, fetch(conn, SOURCES["members"], ep.LEGISLATORS_SOCIAL))
    committees = members.save_committees(
        conn, fetch(conn, SOURCES["members"], ep.COMMITTEES), fetch(conn, SOURCES["members"], ep.COMMITTEE_MEMBERSHIP)
    )
    conn.commit()
    return {"members": count, "links": links, "committees": committees[0], "committee_seats": committees[1]}


def sync_house(conn, year, deadline):
    congress, session = votes.congress_for_year(year), votes.session_for_year(year)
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
        if not xml or not votes.is_house_vote(xml):
            misses += 1
            number += 1
            continue
        misses = 0
        archive(SOURCES["house"], f"{year}_roll{number}", xml)
        votes.save(conn, *votes.parse_house(xml, url))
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
    for number in votes.parse_senate_menu(menu):
        if number in have:
            continue
        if added >= limit or time.time() >= deadline:
            break
        url = ep.SENATE_VOTE.format(congress=congress, session=session, number=number)
        xml = fetch(conn, SOURCES["senate"], url, delay=SENATE_DELAY)
        archive(SOURCES["senate"], f"{congress}_{session}_{number}", xml)
        _, missing = votes.save(conn, *votes.parse_senate(xml, url))
        unknown.update(missing)
        conn.commit()
        added += 1
    return added, sorted(unknown)


def sync_votes(conn, deadline, today=None, senate_max=SENATE_PER_RUN):
    today = today or date.today()
    congress = votes.congress_for_year(today.year)
    first_year = votes.year_for(congress, 1)
    result = {"house": 0, "senate": 0, "unknown_senators": []}
    for year in range(first_year, today.year + 1):
        result["house"] += sync_house(conn, year, deadline)
    for session in (1, 2):
        if votes.year_for(congress, session) <= today.year:
            try:
                added, unknown = sync_senate(conn, congress, session, deadline, senate_max - result["senate"])
            except Blocked as e:
                result["senate_blocked"] = str(e)
                break
            result["senate"] += added
            result["unknown_senators"] += unknown
    return result


def import_archived(conn, folder):
    result = {"house": 0, "senate": 0, "skipped": 0, "unknown_senators": set()}
    for path in sorted(Path(folder).rglob("*.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            xml = f.read()
        if votes.is_house_vote(xml):
            meta = votes.parse_house(xml, None)
            chamber = "house"
        elif "<roll_call_vote" in xml[:500]:
            meta = votes.parse_senate(xml, None)
            chamber = "senate"
        else:
            result["skipped"] += 1
            continue
        roll, ballots = meta
        roll["source_url"] = votes.source_url(roll)
        _, missing = votes.save(conn, roll, ballots)
        result["unknown_senators"].update(m for m in missing if m)
        result[chamber] += 1
    conn.commit()
    result["unknown_senators"] = sorted(result["unknown_senators"])
    return result


def import_archived_bills(conn, folder):
    latest = {}
    for path in sorted(Path(folder).rglob("*.gz")):
        latest[path.name.rsplit("_", 1)[0]] = path
    saved = 0
    for bill_id, path in latest.items():
        row = conn.execute("SELECT source_modified FROM bills WHERE id=?", (bill_id,)).fetchone()
        if row is None:
            continue
        with gzip.open(path, "rt", encoding="utf-8") as f:
            bills.save(conn, bills.parse_bill(f.read()), row["source_modified"], now())
        saved += 1
    conn.commit()
    return {"bills": saved}


def queue_from_govinfo(conn, congress):
    queued = 0
    for bill_type in bills.TYPES:
        listing = fetch(conn, SOURCES["govinfo"], ep.GOVINFO_LISTING.format(congress=congress, bill_type=bill_type))
        for f in bills.parse_listing(listing):
            queued += queue(conn, f["path"], f["bill_id"], f["modified"])
    conn.commit()
    return queued


def queue(conn, path, bill_id, modified):
    modified = utc_stamp(modified)
    cur = conn.execute(
        "INSERT INTO bill_files (path, bill_id, listed_modified) VALUES (?, ?, ?)"
        " ON CONFLICT(path) DO UPDATE SET listed_modified=excluded.listed_modified"
        " WHERE excluded.listed_modified > bill_files.listed_modified",
        (path, bill_id, modified),
    )
    return cur.rowcount


def queue_from_api(conn, congress, since, key):
    queued, offset, fresh = 0, 0, 0
    while True:
        text = fetch(
            conn,
            SOURCES["api"],
            congress_api.bills_url(congress, since, offset),
            headers={"X-Api-Key": key},
            delay=(1.0, 2.0),
        )
        rows, more = congress_api.parse_bill_list(text)
        for r in rows:
            queued += queue(conn, r["path"], r["bill_id"], r["updated"])
            fresh += conn.execute(
                "UPDATE bills SET latest_action_date=?, latest_action=? WHERE id=?"
                " AND COALESCE(latest_action_date, '') < ?",
                (r["latest_action_date"], r["latest_action"], r["bill_id"], r["latest_action_date"] or ""),
            ).rowcount
        conn.commit()
        offset += len(rows)
        if not more or not rows:
            return {"queued": queued, "latest_action_refreshed": fresh, "seen": offset}


def fetch_queued(conn, deadline, limit):
    done, missing = 0, 0
    rows = conn.execute(
        "SELECT path, bill_id, listed_modified FROM bill_files"
        " WHERE fetched_modified IS NULL OR listed_modified > fetched_modified"
        " ORDER BY listed_modified DESC LIMIT ?",
        (limit,),
    ).fetchall()
    for r in rows:
        if time.time() >= deadline:
            break
        xml = fetch(conn, SOURCES["govinfo"], r["path"], missing_ok=True)
        stamp = now()
        if xml is None:
            missing += 1
            continue
        archive(SOURCES["govinfo"], r["bill_id"], xml)
        bills.save(conn, bills.parse_bill(xml), r["listed_modified"], now())
        conn.execute("UPDATE bill_files SET fetched_modified=? WHERE path=?", (stamp, r["path"]))
        conn.commit()
        done += 1
    return {"fetched": done, "not_on_govinfo_yet": missing}


def last_api_sync(conn):
    row = conn.execute(
        "SELECT MAX(started_at) FROM crawl_runs WHERE job='bills' AND status='complete' AND note ILIKE '%api ok%'"
    ).fetchone()
    if row[0]:
        return (datetime.strptime(row[0], "%Y-%m-%dT%H:%M:%SZ") - timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def sync_trades(conn, years, deadline, budget=300):
    listed = 0
    for year in years:
        index = fetch(
            conn, SOURCES["disclosures"], ep.HOUSE_DISCLOSURE_INDEX.format(year=year), raw=True, missing_ok=True
        )
        if index is None:
            continue
        for filing in trades.parse_index(index, year):
            trades.save_filing(conn, filing)
            listed += 1
        conn.commit()
    conn.execute(
        "UPDATE stock_trades SET bioguide_id = (SELECT f.bioguide_id FROM ptr_filings f"
        " WHERE f.filing_id = stock_trades.filing_id) WHERE bioguide_id IS NULL"
    )
    conn.commit()
    done = Counter()
    todo = conn.execute(
        "SELECT filing_id, year, source_url, status FROM ptr_filings WHERE chamber = 'house' AND read_by IS NULL"
        " AND (status = 'listed' OR (status IN ('parsed', 'no_trades_found', 'failed') AND parser IS DISTINCT FROM ?))"
        " ORDER BY status = 'listed' DESC, filing_date DESC",
        (trades.PARSER,),
    ).fetchall()
    for row in todo:
        path = DATA / "raw" / "ptr" / str(row["year"]) / f"{row['filing_id']}.pdf"
        if time.time() >= deadline or (not path.exists() and budget <= 0):
            done["left"] += 1
            continue
        if not path.exists():
            budget -= 1
            pdf = fetch(conn, SOURCES["disclosures"], row["source_url"], raw=True, missing_ok=True)
            if pdf is None:
                if row["status"] == "listed":
                    conn.execute("UPDATE ptr_filings SET status='missing' WHERE filing_id=?", (row["filing_id"],))
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(pdf)
        try:
            filing = parse(path)
            if filing.kind == "paper":
                conn.execute("UPDATE ptr_filings SET status='paper' WHERE filing_id=?", (row["filing_id"],))
                done["paper"] += 1
            else:
                trades.save_trades(conn, row["filing_id"], *trades.from_filing(filing))
                done["parsed"] += 1
        except Exception as e:
            conn.rollback()
            conn.execute(
                "UPDATE ptr_filings SET status='failed', error=?, parser=? WHERE filing_id=?",
                (f"{type(e).__name__}: {e}"[:500], trades.PARSER, row["filing_id"]),
            )
            done["failed"] += 1
        conn.commit()
    return {"filings_listed": listed, "parsed": 0, "failed": 0, **done}
