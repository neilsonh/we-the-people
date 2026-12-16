from datetime import date

from core.congress import congress_for_year
from core.fetch import Blocked
from core.settings import api_key
from federal.floor import nominations, schedule


def floor_job(conn):
    parts = {
        "house": lambda: schedule.sync_house(conn),
        "senate_sessions": lambda: schedule.sync_senate_sessions(conn),
        "nominations_on_calendar": lambda: nominations.sync_calendar(conn),
    }
    key = api_key()
    if key:
        parts["nominations"] = lambda: nominations.sync_status(conn, key, congress_for_year(date.today().year))
    result = {}
    for name, part in parts.items():
        try:
            result[name] = part()
        except (Blocked, IOError, ValueError, SyntaxError) as e:
            conn.rollback()
            result[name] = {"blocked" if isinstance(e, Blocked) else "failed": str(e)[:200]}
    if all(isinstance(v, dict) and ("blocked" in v or "failed" in v) for v in result.values()):
        raise Blocked(f"every floor source failed: {result}")
    return result
