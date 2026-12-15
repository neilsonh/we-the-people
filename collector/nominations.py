import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import endpoints as ep
from db import utc_stamp
from fetch import archive, fetch

API_SOURCE = "api.congress.gov"
SENATE_SOURCE = "senate.gov"
SENATE_DELAY = (8.0, 14.0)


def list_url(congress, since, offset):
    url = f"{ep.CONGRESS_API}/nomination/{congress}?sort=updateDate+asc&limit=250&offset={offset}&format=json"
    return url + (f"&fromDateTime={since}" if since else "")


def parse_list(text):
    data = json.loads(text)
    rows = []
    for n in data.get("nominations", []):
        latest = n.get("latestAction") or {}
        part = int(n.get("partNumber") or 0)
        rows.append(
            {
                "citation": n["citation"],
                "congress": int(n["congress"]),
                "number": int(n["number"]),
                "part": part,
                "organization": n.get("organization"),
                "military": int(bool((n.get("nominationType") or {}).get("isMilitary"))),
                "received_date": n.get("receivedDate"),
                "latest_action_date": latest.get("actionDate"),
                "latest_action": latest.get("text"),
                "updated": utc_stamp(n.get("updateDate")),
            }
        )
    return rows, (data.get("pagination") or {}).get("next") is not None


def parse_calendar(text):
    rows = []
    for n in ET.fromstring(text).iter("Nomination"):
        committee = n.find("Committees/CommitteeReferrals/Committee/CommitteeFullName")
        rows.append(
            {
                "citation": (n.findtext("NominationDisplayNumber") or "").strip(),
                "description": " ".join((n.findtext("ReportingDescription") or "").split()),
                "calendar_number": (n.findtext("ExecutiveCalendarNumber") or "").strip() or None,
                "committee": committee.text.strip() if committee is not None and committee.text else None,
            }
        )
    return [r for r in rows if r["citation"]]


def save_list(conn, rows):
    for r in rows:
        cols = list(r)
        conn.execute(
            f"INSERT INTO nominations ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
            " ON CONFLICT(citation) DO UPDATE SET " + ", ".join(f"{c}=excluded.{c}" for c in cols if c != "citation"),
            [r[c] for c in cols],
        )
        if r["latest_action_date"] and r["latest_action"]:
            conn.execute(
                "INSERT INTO nomination_actions (citation, action_date, text) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                (r["citation"], r["latest_action_date"], r["latest_action"]),
            )


def save_calendar(conn, rows):
    conn.execute("UPDATE nominations SET on_calendar = 0")
    for r in rows:
        conn.execute(
            "INSERT INTO nominations (citation, description, calendar_number, committee, on_calendar)"
            " VALUES (?, ?, ?, ?, 1) ON CONFLICT(citation) DO UPDATE SET description=excluded.description,"
            " calendar_number=excluded.calendar_number, committee=excluded.committee, on_calendar=1",
            (r["citation"], r["description"], r["calendar_number"], r["committee"]),
        )
    return len(rows)


def since(conn):
    newest = conn.execute("SELECT MAX(updated) FROM nominations").fetchone()[0]
    if not newest:
        return None
    return (datetime.strptime(newest, "%Y-%m-%dT%H:%M:%SZ") - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def sync_status(conn, key, congress):
    start, offset, seen = since(conn), 0, 0
    while True:
        text = fetch(conn, API_SOURCE, list_url(congress, start, offset), headers={"X-Api-Key": key}, delay=(1.0, 2.0))
        rows, more = parse_list(text)
        save_list(conn, rows)
        conn.commit()
        seen += len(rows)
        if not more or not rows:
            return seen
        offset += len(rows)


def sync_calendar(conn):
    rows = []
    for url in ep.SENATE_NOMINATIONS_ON_CALENDAR:
        text = fetch(conn, SENATE_SOURCE, url, delay=SENATE_DELAY)
        archive(SENATE_SOURCE, url.rsplit("/", 1)[1].removesuffix(".xml"), text)
        rows += parse_calendar(text)
    count = save_calendar(conn, rows)
    conn.commit()
    return count
