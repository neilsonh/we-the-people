import re
import xml.etree.ElementTree as ET
from datetime import datetime

import endpoints as ep

POSITION = {
    "yea": "yea",
    "aye": "yea",
    "nay": "nay",
    "no": "nay",
    "present": "present",
    "not voting": "not_voting",
    "guilty": "yea",
    "not guilty": "nay",
}
PROCEDURAL = (
    "table",
    "adjourn",
    "previous question",
    "recommit",
    "motion to proceed",
    "journal",
    "point of order",
    "appeal the ruling",
    "motion to instruct",
    "motion to discharge",
    "reconsider",
)
PASSAGE = (
    "passage",
    "pass",
    "agreeing to the resolution",
    "agree",
    "concur",
    "adoption",
    "conference report",
    "joint resolution",
)
BILL_TYPES = {"hr", "s", "hres", "sres", "hjres", "sjres", "hconres", "sconres"}


def congress_for_year(year):
    return (year - 1789) // 2 + 1


def session_for_year(year):
    return 1 if year % 2 == 1 else 2


def year_for(congress, session):
    return 1789 + 2 * (congress - 1) + (session - 1)


def source_url(roll):
    if roll["chamber"] == "house":
        return ep.HOUSE_VOTE.format(year=year_for(roll["congress"], roll["session"]), number=roll["number"])
    return ep.SENATE_VOTE.format(congress=roll["congress"], session=roll["session"], number=roll["number"])


def bill_id(text, congress):
    if not text:
        return None
    m = re.match(r"^\s*([A-Za-z][A-Za-z.\s]*?)\s*(\d+)\s*$", text)
    if not m:
        return None
    kind = re.sub(r"[^a-z]", "", m.group(1).lower())
    if kind not in BILL_TYPES:
        return None
    return f"{kind}{int(m.group(2))}-{congress}"


def category(question, description=""):
    q = (question or "").lower()
    d = (description or "").lower()
    if "quorum" in q:
        return "quorum"
    if "election of the speaker" in q or "election of the speaker" in d:
        return "election"
    if "veto" in q or "objections of the president" in q or "notwithstanding the objections" in q:
        return "veto_override"
    if "cloture" in q:
        return "cloture"
    if "nomination" in q or "to confirm" in q:
        return "nomination"
    if d.startswith("providing for consideration") or any(k in q for k in PROCEDURAL):
        return "procedural"
    if "amendment" in q and "concur" not in q and "senate amendment" not in q:
        return "amendment"
    if any(k in q for k in PASSAGE):
        return "passage"
    return "other"


def text(el, path):
    found = el.find(path)
    return re.sub(r"\s+", " ", found.text).strip() if found is not None and found.text else None


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def is_house_vote(xml):
    return "<rollcall-vote" in xml[:500]


def parse_house(xml, url):
    root = ET.fromstring(xml)
    meta = root.find("vote-metadata")
    congress = int(text(meta, "congress"))
    session = 1 if text(meta, "session").startswith("1") else 2
    number = int(text(meta, "rollcall-num"))
    day = datetime.strptime(text(meta, "action-date"), "%d-%b-%Y").date().isoformat()
    time_el = meta.find("action-time")
    question = text(meta, "vote-question")
    totals = meta.find("vote-totals/totals-by-vote")
    roll = {
        "id": f"h{congress}-{session}-{number}",
        "chamber": "house",
        "congress": congress,
        "session": session,
        "number": number,
        "vote_date": day,
        "vote_time": time_el.get("time-etz") if time_el is not None else None,
        "question": question,
        "description": text(meta, "vote-desc"),
        "category": category(question, text(meta, "vote-desc")),
        "result": text(meta, "vote-result"),
        "requires": text(meta, "vote-type"),
        "bill_id": bill_id(text(meta, "legis-num"), congress),
        "nomination": None,
        "amendment": text(meta, "amendment-num"),
        "yea": to_int(text(totals, "yea-total")) if totals is not None else None,
        "nay": to_int(text(totals, "nay-total")) if totals is not None else None,
        "present": to_int(text(totals, "present-total")) if totals is not None else None,
        "not_voting": to_int(text(totals, "not-voting-total")) if totals is not None else None,
        "source_url": url,
    }
    ballots = []
    for rv in root.iter("recorded-vote"):
        leg = rv.find("legislator")
        raw = text(rv, "vote") or ""
        ballots.append(
            {
                "member": leg.get("name-id"),
                "lis": None,
                "party": leg.get("party"),
                "position": POSITION.get(raw.lower(), "other"),
                "choice": None if raw.lower() in POSITION else raw,
            }
        )
    return roll, ballots


def parse_senate_menu(xml):
    root = ET.fromstring(xml)
    return sorted(int(v.findtext("vote_number")) for v in root.iter("vote"))


def parse_senate(xml, url):
    root = ET.fromstring(xml)
    congress, session, number = int(text(root, "congress")), int(text(root, "session")), int(text(root, "vote_number"))
    stamp = text(root, "vote_date")
    when = datetime.strptime(re.sub(r"\s+", " ", stamp), "%B %d, %Y, %I:%M %p")
    question = text(root, "question") or text(root, "vote_question_text")
    doc_type, doc_number = text(root, "document/document_type"), text(root, "document/document_number")
    nomination = f"{doc_type}{doc_number}" if doc_type == "PN" else None
    bill = None if nomination else bill_id(f"{doc_type or ''} {doc_number or ''}", congress)
    if not bill:
        bill = bill_id(text(root, "amendment/amendment_to_document_number"), congress)
    amendment = text(root, "amendment/amendment_number")
    roll = {
        "id": f"s{congress}-{session}-{number}",
        "chamber": "senate",
        "congress": congress,
        "session": session,
        "number": number,
        "vote_date": when.date().isoformat(),
        "vote_time": when.strftime("%H:%M"),
        "question": question,
        "description": text(root, "vote_title") or text(root, "vote_document_text"),
        "category": category(f"{question or ''} {text(root, 'vote_question_text') or ''}", text(root, "vote_title")),
        "result": text(root, "vote_result"),
        "requires": text(root, "majority_requirement"),
        "bill_id": bill,
        "nomination": nomination,
        "amendment": amendment,
        "yea": to_int(text(root, "count/yeas")),
        "nay": to_int(text(root, "count/nays")),
        "present": to_int(text(root, "count/present")),
        "not_voting": to_int(text(root, "count/absent")),
        "source_url": url,
    }
    ballots = []
    for m in root.iter("member"):
        raw = text(m, "vote_cast") or ""
        ballots.append(
            {
                "member": None,
                "lis": text(m, "lis_member_id"),
                "party": text(m, "party"),
                "position": POSITION.get(raw.lower(), "other"),
                "choice": None if raw.lower() in POSITION else raw,
            }
        )
    return roll, ballots


def save(conn, roll, ballots):
    lis = {
        r["lis_id"]: r["bioguide_id"]
        for r in conn.execute("SELECT lis_id, bioguide_id FROM members WHERE lis_id IS NOT NULL")
    }
    cols = list(roll)
    conn.execute(
        f"INSERT INTO roll_calls ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) ON CONFLICT (id) DO UPDATE SET "
        + ", ".join(f"{c}=excluded.{c}" for c in cols if c != "id"),
        [roll[c] for c in cols],
    )
    rows, unknown = [], []
    for b in ballots:
        member = b["member"] or lis.get(b["lis"])
        if not member:
            unknown.append(b["lis"])
            continue
        rows.append((roll["id"], member, b["position"], b["choice"], b["party"]))
    conn.execute("DELETE FROM votes WHERE roll_call_id=?", (roll["id"],))
    conn.executemany(
        "INSERT INTO votes (roll_call_id, bioguide_id, position, choice, party) VALUES (?, ?, ?, ?, ?)", rows
    )
    return len(rows), unknown
