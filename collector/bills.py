import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime

from endpoints import CONGRESS_GOV_BILL

TYPES = ("hr", "s", "hjres", "sjres", "hconres", "sconres", "hres", "sres")
CODES = {
    "8000": "passed_house_date",
    "17000": "passed_senate_date",
    "28000": "to_president_date",
    "31000": "vetoed_date",
    "36000": "became_law_date",
}
CONGRESS_GOV = {
    "hr": "house-bill",
    "s": "senate-bill",
    "hjres": "house-joint-resolution",
    "sjres": "senate-joint-resolution",
    "hconres": "house-concurrent-resolution",
    "sconres": "senate-concurrent-resolution",
    "hres": "house-resolution",
    "sres": "senate-resolution",
}


def parse_listing(text):
    out = []
    for f in json.loads(text).get("files", []):
        m = re.match(r"BILLSTATUS-(\d+)([a-z]+)(\d+)\.xml$", f.get("name", ""))
        if not m or f.get("folder"):
            continue
        modified = datetime.strptime(f["formattedLastModifiedTime"], "%d-%b-%Y %H:%M").strftime("%Y-%m-%dT%H:%M:%SZ")
        out.append({"path": f["link"], "bill_id": f"{m.group(2)}{int(m.group(3))}-{m.group(1)}", "modified": modified})
    return out


def ordinal(n):
    suffix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def t(el, path):
    found = el.find(path)
    return found.text.strip() if found is not None and found.text and found.text.strip() else None


def plain(markup):
    text = re.sub(r"<\s*/?\s*p[^>]*>", "\n\n", markup or "")
    text = re.sub(r"<\s*li[^>]*>", "\n- ", re.sub(r"<\s*br[^>]*>", "\n", text))
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n\s*", "\n\n", text).strip()


def chamber_of(source):
    s = (source or "").lower()
    return "house" if "house" in s else "senate" if "senate" in s else None


def current_short_title(bill):
    titles = [(t(i, "titleType") or "", t(i, "title")) for i in bill.findall("titles/item")]
    shorts = [title for kind, title in titles if kind.startswith("Short Title") and title]
    display = next((title for kind, title in titles if kind == "Display Title"), None)
    if display in shorts:
        return display
    return shorts[0] if shorts else None


def parse_bill(xml):
    bill = ET.fromstring(xml).find("bill")
    congress = int(t(bill, "congress"))
    bill_type = t(bill, "type").lower()
    number = int(t(bill, "number"))
    bid = f"{bill_type}{number}-{congress}"
    short = current_short_title(bill)
    sponsor = bill.find("sponsors/item")
    row = {
        "id": bid,
        "congress": congress,
        "bill_type": bill_type,
        "number": number,
        "title": t(bill, "title"),
        "short_title": short,
        "sponsor_id": t(sponsor, "bioguideId") if sponsor is not None else None,
        "introduced_date": t(bill, "introducedDate"),
        "policy_area": t(bill, "policyArea/name"),
        "latest_action_date": t(bill, "latestAction/actionDate"),
        "latest_action": t(bill, "latestAction/text"),
        "law_number": t(bill, "laws/item/number"),
        "url": CONGRESS_GOV_BILL.format(
            ordinal=ordinal(congress), bill_type=CONGRESS_GOV.get(bill_type, bill_type), number=number
        ),
        **{c: None for c in CODES.values()},
    }
    actions = []
    for item in bill.findall("actions/item"):
        date, text = t(item, "actionDate"), t(item, "text")
        if not date or not text:
            continue
        code = t(item, "actionCode")
        if code in CODES and (row[CODES[code]] is None or date < row[CODES[code]]):
            row[CODES[code]] = date
        actions.append(
            {
                "action_date": date,
                "action_code": code,
                "action_type": t(item, "type"),
                "chamber": chamber_of(t(item, "sourceSystem/name")),
                "text": text,
            }
        )
    actions.sort(key=lambda a: a["action_date"])
    if row["law_number"] and not row["became_law_date"]:
        row["became_law_date"] = next(
            (a["action_date"] for a in reversed(actions) if a["text"].startswith("Became Public Law")),
            row["latest_action_date"],
        )
    summaries = [
        {
            "version_code": t(s, "versionCode"),
            "action_date": t(s, "actionDate"),
            "action_desc": t(s, "actionDesc"),
            "text": plain(t(s, "text")),
        }
        for s in bill.findall("summaries/summary")
        if t(s, "text")
    ]
    cosponsors = [
        {
            "bioguide_id": t(c, "bioguideId"),
            "is_original": int(t(c, "isOriginalCosponsor") == "True"),
            "sponsored_date": t(c, "sponsorshipDate"),
            "withdrawn_date": t(c, "sponsorshipWithdrawnDate"),
        }
        for c in bill.findall("cosponsors/item")
        if t(c, "bioguideId")
    ]
    return row, actions, summaries, cosponsors


def save(conn, parsed, modified, at):
    row, actions, summaries, cosponsors = parsed
    row = row | {"source_modified": modified, "updated_at": at}
    cols = list(row)
    conn.execute(
        f"INSERT OR REPLACE INTO bills ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        [row[c] for c in cols],
    )
    for table in ("bill_actions", "bill_summaries", "bill_cosponsors"):
        conn.execute(f"DELETE FROM {table} WHERE bill_id=?", (row["id"],))
    conn.executemany(
        "INSERT INTO bill_actions (bill_id, seq, action_date, action_code, action_type, chamber, text)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (row["id"], i, a["action_date"], a["action_code"], a["action_type"], a["chamber"], a["text"])
            for i, a in enumerate(actions)
        ],
    )
    conn.executemany(
        "INSERT OR REPLACE INTO bill_summaries (bill_id, version_code, action_date, action_desc, text)"
        " VALUES (?, ?, ?, ?, ?)",
        [(row["id"], s["version_code"], s["action_date"], s["action_desc"], s["text"]) for s in summaries],
    )
    conn.executemany(
        "INSERT OR REPLACE INTO bill_cosponsors (bill_id, bioguide_id, is_original, sponsored_date,"
        " withdrawn_date) VALUES (?, ?, ?, ?, ?)",
        [(row["id"], c["bioguide_id"], c["is_original"], c["sponsored_date"], c["withdrawn_date"]) for c in cosponsors],
    )
