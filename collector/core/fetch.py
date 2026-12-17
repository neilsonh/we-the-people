import gzip
import re
from datetime import datetime, timedelta, timezone

import scraper
from core.db import now
from core.settings import DATA

BLOCK_CODES = {401, 403, 429}
PASSING_CODES = {0, 500, 502, 503, 504}
RETRY_WAITS = ((25, 35), (100, 140))
PAUSE_HOURS, MAX_PAUSE_HOURS = 6, 48
DELAY = (1.5, 3.0)


class Blocked(Exception):
    pass


def paused_until(conn, source):
    row = conn.execute("SELECT paused_until FROM source_state WHERE source=?", (source,)).fetchone()
    if row and row["paused_until"] and row["paused_until"] > now():
        return row["paused_until"]
    return None


def fetch(conn, source, url, body=None, delay=DELAY, missing_ok=False, headers=None, raw=False):
    until = paused_until(conn, source)
    if until:
        raise Blocked(f"{source}: paused until {until}")
    scraper.wait(delay)
    status, data = scraper.request(url, body, headers=headers)
    for wait in RETRY_WAITS:
        if status not in PASSING_CODES:
            break
        scraper.wait(wait)
        status, data = scraper.request(url, body, headers=headers)
    text = data.decode("utf-8", "replace")
    binary = data[:4] in (b"%PDF", b"PK\x03\x04") or data[:2] == b"\x1f\x8b"
    if status in BLOCK_CODES or (status and not binary and scraper.looks_challenged(text)):
        record_block(conn, source, f"HTTP {status} on {url}: {snippet(text)}")
        raise Blocked(f"{source}: HTTP {status}")
    if status == 404 and missing_ok:
        return None
    if status != 200:
        raise IOError(f"{source}: HTTP {status} on {url}: {text[:200]}")
    record_success(conn, source)
    return data if raw else text


def archive(source, name, text):
    stamp = datetime.now(timezone.utc)
    folder = DATA / "raw" / source.replace(":", "_") / stamp.strftime("%Y-%m-%d")
    folder.mkdir(parents=True, exist_ok=True)
    with gzip.open(folder / f"{name}_{stamp.strftime('%H%M%S')}.gz", "wt", encoding="utf-8") as f:
        f.write(text)


def record_success(conn, source):
    conn.execute(
        "INSERT INTO source_state (source, failures) VALUES (?, 0)"
        " ON CONFLICT(source) DO UPDATE SET failures=0, paused_until=NULL",
        (source,),
    )


def record_block(conn, source, error):
    row = conn.execute("SELECT failures FROM source_state WHERE source=?", (source,)).fetchone()
    failures = (row["failures"] if row else 0) + 1
    hours = min(PAUSE_HOURS * 2 ** (failures - 1), MAX_PAUSE_HOURS)
    until = (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute(
        "INSERT INTO source_state (source, paused_until, failures, last_error) VALUES (?, ?, ?, ?)"
        " ON CONFLICT(source) DO UPDATE SET paused_until=excluded.paused_until,"
        " failures=excluded.failures, last_error=excluded.last_error",
        (source, until, failures, error),
    )
    conn.commit()


def snippet(text, size=160):
    return " ".join(re.sub(r"<[^>]+>", " ", text or "").split())[:size]
