import gzip
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from core.congress import congress_for_year
from core.db import now, utc_stamp
from core.fetch import Blocked, archive, fetch
from core.settings import api_key
from federal.bills import billstatus, congress_api
from federal.bills import endpoints as ep

SOURCES = {"govinfo": "govinfo.gov", "api": "api.congress.gov"}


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
            billstatus.save(conn, billstatus.parse_bill(f.read()), row["source_modified"], now())
        saved += 1
    conn.commit()
    return {"bills": saved}


def queue_from_govinfo(conn, congress):
    queued = 0
    for bill_type in billstatus.TYPES:
        listing = fetch(conn, SOURCES["govinfo"], ep.GOVINFO_LISTING.format(congress=congress, bill_type=bill_type))
        for f in billstatus.parse_listing(listing):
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
        billstatus.save(conn, billstatus.parse_bill(xml), r["listed_modified"], now())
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


def bills_job(conn, deadline, budget, today=None):
    today = today or date.today()
    congress = congress_for_year(today.year)
    result, notes, api_ok = {}, [], False
    empty = conn.execute("SELECT COUNT(*) FROM bill_files").fetchone()[0] == 0
    key = api_key()
    if key:
        since = last_api_sync(conn) or f"{(today - timedelta(days=2)).isoformat()}T00:00:00Z"
        try:
            result["api"] = queue_from_api(conn, congress, since, key)
            api_ok = True
            notes.append("api ok")
        except (IOError, Blocked, ValueError, KeyError) as e:
            notes.append(f"api failed, fell back to govinfo listing: {e}")
    else:
        notes.append("no CONGRESS_API_KEY, using govinfo listing")
    if not api_ok or empty or today.weekday() == 6:
        result["govinfo_queued"] = queue_from_govinfo(conn, congress)
    result |= fetch_queued(conn, deadline, budget)
    result["note"] = "; ".join(notes)
    return result
