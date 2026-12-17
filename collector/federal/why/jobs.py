import time

from core.fetch import Blocked
from core.settings import api_key
from federal.why import bill_text, record, reports

WHY_BUDGET = 2000


def why_job(conn, deadline):
    parts = {"bill_text": lambda until: bill_text.sync(conn, until, WHY_BUDGET, time.time)}
    key = api_key()
    if key:
        parts = {
            "statements": lambda until: record.sync(conn, key, until, WHY_BUDGET, time.time),
            "reports": lambda until: reports.sync(conn, key, until, WHY_BUDGET, time.time),
        } | parts
    result = {}
    for i, (name, part) in enumerate(parts.items()):
        share = time.time() + (deadline - time.time()) / (len(parts) - i)
        try:
            result[name] = part(share)
        except (Blocked, IOError, ValueError) as e:
            conn.rollback()
            result[name] = {"blocked" if isinstance(e, Blocked) else "failed": str(e)[:200]}
    return result
