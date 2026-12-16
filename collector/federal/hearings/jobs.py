import time
from datetime import date

from core.congress import congress_for_year
from core.settings import api_key
from federal.hearings import meetings


def hearings_job(conn, deadline):
    key = api_key()
    if not key:
        return {"skipped": "no CONGRESS_API_KEY"}
    return meetings.sync(conn, key, congress_for_year(date.today().year), deadline, time.time)
