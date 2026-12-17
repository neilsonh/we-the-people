import html
import json
import re
from datetime import datetime, timedelta, timezone

from core.db import now
from core.fetch import fetch
from federal.why import endpoints as ep

API_SOURCE = "api.govinfo.gov"
SOURCE = "govinfo.gov"
DELAY = (0.5, 1.5)
CITATION = re.compile(r"^([HS])\. Rept\. (\d+)-(\d+)(?:,Part (\d+))?$")
RETRY_MISSING_DAYS = 7


def location(citation):
    m = CITATION.match(citation or "")
    if not m:
        return None
    chamber, congress, number, part = m.groups()
    return f"CRPT-{congress}{chamber.lower()}rpt{number}", int(part or 1)


def published_file(listing, package, part):
    files = {g.get("granuleId") for g in json.loads(listing).get("granules") or []}
    wanted = [f"{package}-pt{part}"] + ([package] if part == 1 else [])
    return next((f for f in wanted if f in files), None)


def plain(markup):
    text = html.unescape(re.sub(r"<[^>]+>", "", markup))
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def queue(conn):
    conn.execute(
        "INSERT INTO committee_reports (citation) SELECT DISTINCT citation FROM bill_reports ON CONFLICT DO NOTHING"
    )


def pending(conn, limit):
    retry = (datetime.now(timezone.utc) - timedelta(days=RETRY_MISSING_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return conn.execute(
        "SELECT citation FROM committee_reports WHERE status IS NULL OR (status='missing' AND fetched_at < ?)"
        " ORDER BY citation DESC LIMIT ?",
        (retry, limit),
    ).fetchall()


def save(conn, citation, package, url, text, status):
    conn.execute(
        "UPDATE committee_reports SET package=?, url=?, text=?, status=?, fetched_at=? WHERE citation=?",
        (package, url, text, status, now(), citation),
    )


def sync(conn, key, deadline, limit, clock):
    queue(conn)
    result = {"saved": 0, "missing": 0, "unsupported": 0}
    for r in pending(conn, limit):
        if clock() >= deadline:
            break
        where = location(r["citation"])
        if where is None:
            save(conn, r["citation"], None, None, None, "unsupported")
            result["unsupported"] += 1
            continue
        package, part = where
        listing = fetch(
            conn,
            API_SOURCE,
            ep.REPORT_PARTS.format(package=package),
            headers={"X-Api-Key": key},
            delay=DELAY,
            missing_ok=True,
        )
        file = published_file(listing, package, part) if listing else None
        if file is None:
            save(conn, r["citation"], package, None, None, "missing")
            result["missing"] += 1
            conn.commit()
            continue
        url = ep.COMMITTEE_REPORT_TEXT.format(package=package, file=file)
        markup = fetch(conn, SOURCE, url, delay=DELAY, missing_ok=True)
        if markup is None or "<pre" not in markup[:2000].lower():
            save(conn, r["citation"], package, url, None, "missing")
            result["missing"] += 1
        else:
            save(conn, r["citation"], package, url, plain(markup), "ok")
            result["saved"] += 1
        conn.commit()
    return result
