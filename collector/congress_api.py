import json
import os
from pathlib import Path

from db import utc_stamp
from endpoints import CONGRESS_API as API
from endpoints import GOVINFO_BILL as GOVINFO_FILE

ENV_FILE = Path(__file__).resolve().parent / ".env"


def setting(name, env_file=None):
    if os.environ.get(name, "").strip():
        return os.environ[name].strip()
    env_file = env_file or ENV_FILE
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() == name and v.strip():
                return v.strip()
    return None


def api_key(env_file=None):
    return setting("CONGRESS_API_KEY", env_file)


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
