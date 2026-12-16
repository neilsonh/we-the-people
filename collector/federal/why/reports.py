import html
import re
from datetime import datetime, timedelta, timezone

from core.db import now
from core.fetch import fetch
from federal.why import endpoints as ep

SOURCE = "govinfo.gov"
DELAY = (0.5, 1.5)
CITATION = re.compile(r"^([HS])\. Rept\. (\d+)-(\d+)(?:,Part (\d+))?$")
RETRY_MISSING_DAYS = 7


def location(citation):
    m = CITATION.match(citation or "")
    if not m:
        return None
    chamber, congress, number, part = m.groups()
    package = f"CRPT-{congress}{chamber.lower()}rpt{number}"
    file = package + (f"-pt{part}" if part and int(part) > 1 else "")
    return package, ep.COMMITTEE_REPORT_TEXT.format(package=package, file=file)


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


def sync(conn, deadline, limit, clock):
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
        package, url = where
        markup = fetch(conn, SOURCE, url, delay=DELAY, missing_ok=True)
        if markup is None or "<pre" not in markup[:2000].lower():
            save(conn, r["citation"], package, url, None, "missing")
            result["missing"] += 1
        else:
            save(conn, r["citation"], package, url, plain(markup), "ok")
            result["saved"] += 1
        conn.commit()
    return result
