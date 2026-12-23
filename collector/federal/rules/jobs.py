from datetime import date, timedelta

from federal.rules import register

FIRST_DAY = date(2025, 1, 1)
RECHECK_DAYS = 14


def first_day_to_fetch(conn, today, backfill):
    newest = register.newest_publication(conn)
    if backfill or not newest:
        return FIRST_DAY
    return max(FIRST_DAY, min(newest, today) - timedelta(days=RECHECK_DAYS))


def federal_rules_job(conn, backfill=False, today=None):
    today = today or date.today()
    start = first_day_to_fetch(conn, today, backfill)
    agencies = register.sync_agencies(conn)
    documents = sum(register.sync_span(conn, a, b) for a, b in register.months(start, today))
    return {"agencies": agencies, "documents": documents, "from": start.isoformat()}
