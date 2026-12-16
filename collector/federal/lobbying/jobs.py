import time
from datetime import date, datetime, timedelta

from core.congress import congress_for_year, year_for
from core.fetch import fetch
from core.settings import setting
from federal.lobbying import endpoints as ep
from federal.lobbying import lda, store

SOURCE = "lda.gov"
ANONYMOUS_DELAY = (4.3, 5.5)
KEY_DELAY = (0.6, 1.0)
KINDS = {
    "filings": (ep.LDA_FILINGS, "lobbying_filings"),
    "contributions": (ep.LDA_CONTRIBUTIONS, "lobbying_contribution_reports"),
}


def years(today):
    first = year_for(congress_for_year(today.year), 1)
    return list(range(first, today.year + 1))


def resume_from(conn, table, year):
    newest = conn.execute(f"SELECT MAX(posted_at) FROM {table} WHERE filing_year=?", (year,)).fetchone()[0]
    if not newest:
        return None
    return (datetime.fromisoformat(newest) - timedelta(hours=1)).isoformat(timespec="seconds")


def sync_kind(conn, kind, year, deadline, headers, delay, index):
    url, table = KINDS[kind]
    since = resume_from(conn, table, year)
    pages, saved, more = 0, 0, True
    while more and time.time() < deadline:
        page_url = url.format(year=year, page=pages + 1) + (f"&filing_dt_posted_after={since}" if since else "")
        results, more = lda.page(fetch(conn, SOURCE, page_url, headers=headers, delay=delay))
        for r in results:
            if kind == "filings":
                store.save_filing(conn, lda.parse_filing(r))
            else:
                store.save_contributions(conn, lda.parse_contributions(r, index))
            saved += 1
        conn.commit()
        pages += 1
    return {"saved": saved, "finished": not more}


def lobbying_job(conn, deadline, today=None):
    key = setting("LDA_API_KEY")
    headers = {"Authorization": f"Token {key}"} if key else None
    delay = KEY_DELAY if key else ANONYMOUS_DELAY
    index = lda.member_index(conn)
    result = {"key": bool(key), "donations_newly_matched": store.rematch(conn, index, lda.match_member)}
    kinds = list(KINDS)
    for i, kind in enumerate(kinds):
        share = time.time() + (deadline - time.time()) / (len(kinds) - i)
        for year in years(today or date.today()):
            if time.time() >= share:
                result[f"{kind}_{year}"] = "out of time"
                continue
            result[f"{kind}_{year}"] = sync_kind(conn, kind, year, share, headers, delay, index)
    return result
