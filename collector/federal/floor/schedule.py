import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta

from core.fetch import archive, fetch
from federal.floor import endpoints as ep
from federal.votes import rollcalls

SOURCE = "docs.house.gov"
SENATE_SOURCE = "senate.gov"
SENATE_DELAY = (8.0, 14.0)
DESIGNATOR = re.compile(r"((?:H|S)\.\s*(?:J\.\s*|Con\.\s*)?(?:R\.|Res\.)|S\.)\s*(\d+)")


def week_of(day):
    return day - timedelta(days=day.weekday())


def bill_for(legis_num, congress):
    found = DESIGNATOR.findall(legis_num or "")
    if not found:
        return None
    kind, number = found[-1]
    return rollcalls.bill_id(f"{kind} {number}", congress)


def parse_house_week(text):
    if not text or not text.lstrip().startswith("<floorschedule"):
        return []
    root = ET.fromstring(text)
    congress = int(root.get("congress-num"))
    week = root.get("week-date")
    items = []
    for category in root.iter("category"):
        for item in category.iter("floor-item"):
            legis = " ".join((item.findtext("legis-num") or "").split())
            doc = item.find("files/file")
            items.append(
                {
                    "chamber": "house",
                    "item_id": item.get("id"),
                    "week": week,
                    "category": category.get("type"),
                    "legis_num": legis,
                    "bill_id": bill_for(legis, congress),
                    "title": " ".join((item.findtext("floor-text") or "").split()),
                    "added": item.get("add-date") or None,
                    "removed": item.get("remove-date") or None,
                    "doc_url": doc.get("doc-url") if doc is not None else None,
                }
            )
    return items


def save(conn, items):
    for row in items:
        cols = list(row)
        conn.execute(
            f"INSERT INTO floor_schedule ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
            " ON CONFLICT(chamber, item_id) DO UPDATE SET "
            + ", ".join(f"{c}=excluded.{c}" for c in cols if c not in ("chamber", "item_id")),
            [row[c] for c in cols],
        )
    return len(items)


def sync_house(conn, today=None):
    monday = week_of(today or date.today())
    result = {}
    for week in (monday, monday + timedelta(days=7)):
        stamp = week.strftime("%Y%m%d")
        text = fetch(conn, SOURCE, ep.HOUSE_FLOOR_WEEK.format(week=stamp), missing_ok=True)
        items = parse_house_week(text)
        if items:
            archive(SOURCE, f"floor_{stamp}", text)
        result[week.isoformat()] = save(conn, items)
    conn.commit()
    return result


def parse_senate_sessions(text):
    rows = []
    for day in ET.fromstring(text).iter("LegislativeDay"):
        for session in day.iter("SessionDay"):
            convene = session.findtext("ConveneDate") or ""
            if not convene:
                continue
            rows.append(
                {
                    "day": convene[:10],
                    "legislative_day": (day.get("LegislativeDayDate") or "")[:10] or None,
                    "convene": convene,
                    "adjourn": session.findtext("AdjournDate") or None,
                    "adjourn_type": session.findtext("AdjournType") or None,
                    "next_convene": session.findtext("NextConveneDate") or None,
                    "next_pro_forma": {"Y": 1, "N": 0}.get((session.findtext("IsNextConveneProforma") or "").strip()),
                }
            )
    return rows


def sync_senate_sessions(conn):
    text = fetch(conn, SENATE_SOURCE, ep.SENATE_SESSIONS, delay=SENATE_DELAY)
    rows = parse_senate_sessions(text)
    for r in rows:
        cols = list(r)
        conn.execute(
            f"INSERT INTO senate_sessions ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
            " ON CONFLICT(day) DO UPDATE SET " + ", ".join(f"{c}=excluded.{c}" for c in cols if c != "day"),
            [r[c] for c in cols],
        )
    conn.commit()
    return len(rows)
