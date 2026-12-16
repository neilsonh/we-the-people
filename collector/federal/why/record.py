import json
import re

from core.db import now, upsert
from core.fetch import fetch
from federal.why import endpoints as ep
from federal.why.reports import plain

API_SOURCE = "api.govinfo.gov"
TEXT_SOURCE = "govinfo.gov"
API_DELAY = (1.0, 2.0)
REMARKS = re.compile(r"Sponsor introductory remarks on measure[.:]?\s*\(?\s*CR ([HSE]\d+)")


def queue(conn):
    rows = conn.execute(
        "SELECT bill_id, action_date, text FROM bill_actions WHERE text ILIKE 'Sponsor introductory remarks%'"
        " OR text ILIKE '%(Sponsor introductory remarks on measure%'"
    ).fetchall()
    for r in rows:
        m = REMARKS.search(r["text"])
        if m:
            conn.execute(
                "INSERT INTO record_remarks (bill_id, day, page) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                (r["bill_id"], r["action_date"], m.group(1)),
            )


def on_page(granules, page):
    pattern = re.compile(rf"-Pg{page}(-\d+)?$")
    return [g for g in granules if pattern.search(g["granuleId"])]


def bill_key(bill_id):
    m = re.match(r"([a-z]+)(\d+)-(\d+)$", bill_id)
    return m.group(1), m.group(2), m.group(3)


def mentions(summary, bill_id):
    want = bill_key(bill_id)
    return any(
        (c.get("type", "").lower(), str(c.get("number")), str(c.get("congress"))) == want
        for ref in summary.get("references") or []
        if ref.get("collectionCode") == "BILLS"
        for c in ref.get("contents") or []
    )


def speakers(summary):
    return sorted({m["bioGuideId"] for m in summary.get("members") or [] if m.get("bioGuideId")})


def granules_for(conn, day, headers):
    url, found = ep.RECORD_GRANULES.format(day=day), []
    while url:
        text = fetch(conn, API_SOURCE, url, headers=headers, delay=API_DELAY, missing_ok=True)
        if text is None:
            return None
        page = json.loads(text)
        found += page.get("granules") or []
        url = page.get("nextPage")
    return found


def summary_of(conn, day, granule, headers):
    url = ep.RECORD_GRANULE_SUMMARY.format(day=day, granule=granule["granuleId"])
    return json.loads(fetch(conn, API_SOURCE, url, headers=headers, delay=API_DELAY))


def matches(summaries, bill_id, sponsor):
    named = [(g, s, "names_bill") for g, s in summaries if mentions(s, bill_id)]
    if named:
        return named
    by_sponsor = [(g, s, "sponsor_on_page") for g, s in summaries if sponsor and sponsor in speakers(s)]
    return by_sponsor if len(by_sponsor) == 1 else []


def pending(conn, limit):
    return conn.execute(
        "SELECT bill_id, day, page FROM record_remarks WHERE checked_at IS NULL ORDER BY day DESC LIMIT ?", (limit,)
    ).fetchall()


def sync(conn, key, deadline, limit, clock):
    queue(conn)
    headers = {"X-Api-Key": key}
    days, result = {}, {"checked": 0, "statements": 0, "not_published": 0}
    for r in pending(conn, limit):
        if clock() >= deadline:
            break
        if r["day"] not in days:
            days[r["day"]] = granules_for(conn, r["day"], headers)
        granules = days[r["day"]]
        if granules is None:
            result["not_published"] += 1
            continue
        sponsor = conn.execute("SELECT sponsor_id FROM bills WHERE id=?", (r["bill_id"],)).fetchone()
        summaries = [(g, summary_of(conn, r["day"], g, headers)) for g in on_page(granules, r["page"])]
        for g, summary, matched_by in matches(summaries, r["bill_id"], sponsor[0] if sponsor else None):
            url = ep.RECORD_TEXT.format(day=r["day"], granule=g["granuleId"])
            markup = fetch(conn, TEXT_SOURCE, url, missing_ok=True)
            upsert(
                conn,
                "bill_statements",
                [
                    {
                        "bill_id": r["bill_id"],
                        "granule_id": g["granuleId"],
                        "day": r["day"],
                        "title": g.get("title"),
                        "matched_by": matched_by,
                        "url": url,
                        "text": plain(markup) if markup else None,
                    }
                ],
                ["bill_id", "granule_id"],
            )
            upsert(
                conn,
                "bill_statement_speakers",
                [{"bill_id": r["bill_id"], "granule_id": g["granuleId"], "bioguide_id": b} for b in speakers(summary)],
                ["bill_id", "granule_id", "bioguide_id"],
            )
            result["statements"] += 1
        conn.execute(
            "UPDATE record_remarks SET checked_at=? WHERE bill_id=? AND day=? AND page=?",
            (now(), r["bill_id"], r["day"], r["page"]),
        )
        conn.commit()
        result["checked"] += 1
    return result
