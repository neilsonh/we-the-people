import json

from core.db import utc_stamp
from core.endpoints import CONGRESS_API as API
from federal.bills.endpoints import GOVINFO_BILL as GOVINFO_FILE


def bills_url(congress, since, offset=0):
    return f"{API}/bill/{congress}?fromDateTime={since}&sort=updateDate+asc&limit=250&offset={offset}&format=json"


def parse_bill_list(text):
    data = json.loads(text)
    out = []
    for b in data.get("bills", []):
        bill_type, number, congress = b["type"].lower(), int(b["number"]), int(b["congress"])
        latest = b.get("latestAction") or {}
        out.append(
            {
                "bill_id": f"{bill_type}{number}-{congress}",
                "congress": congress,
                "bill_type": bill_type,
                "number": number,
                "title": b.get("title"),
                "latest_action_date": latest.get("actionDate"),
                "latest_action": latest.get("text"),
                "updated": utc_stamp(b.get("updateDateIncludingText") or b.get("updateDate")),
                "path": GOVINFO_FILE.format(congress=congress, bill_type=bill_type, number=number),
            }
        )
    return out, (data.get("pagination") or {}).get("next") is not None
