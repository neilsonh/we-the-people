import json
import re
import unicodedata

BILL = re.compile(
    r"\b(H\.?\s?R\.?|S\.?|H\.?\s?J\.?\s?Res\.?|S\.?\s?J\.?\s?Res\.?|H\.?\s?Res\.?|S\.?\s?Res\.?"
    r"|H\.?\s?Con\.?\s?Res\.?|S\.?\s?Con\.?\s?Res\.?)\s?(\d{1,5})\b",
    re.I,
)
TITLES = re.compile(
    r"\b(the|honorable|hon|congressman|congresswoman|congressmember|rep|representative|senator|sen|mr|mrs|ms|dr|leader|speaker|whip|federal|candidate|canidate)\b\.?",
    re.I,
)


def page(text):
    data = json.loads(text)
    return data.get("results", []), data.get("next") is not None


def money(value):
    return float(value) if value not in (None, "") else None


def person(p):
    if not p:
        return None
    return (
        " ".join(x for x in (p.get("first_name"), p.get("middle_name"), p.get("last_name"), p.get("suffix")) if x)
        or None
    )


def bill_mentions(text, congress):
    found = {}
    for kind, number in BILL.findall(text or ""):
        bill_id = f"{re.sub(r'[^a-z]', '', kind.lower())}{int(number)}-{congress}"
        found.setdefault(bill_id, f"{kind} {number}".strip())
    return found


def congress_of(year):
    return (year - 1789) // 2 + 1


def parse_filing(f):
    registrant, client = f.get("registrant") or {}, f.get("client") or {}
    congress = congress_of(int(f["filing_year"]))
    activities, lobbyists, targets, bills = [], [], [], []
    for seq, a in enumerate(f.get("lobbying_activities") or []):
        activities.append(
            {
                "seq": seq,
                "issue_code": a.get("general_issue_code"),
                "issue": a.get("general_issue_code_display"),
                "description": a.get("description"),
            }
        )
        for entry in a.get("lobbyists") or []:
            lob = entry.get("lobbyist") or {}
            if lob.get("id") is not None:
                lobbyists.append(
                    {
                        "seq": seq,
                        "lobbyist_id": lob["id"],
                        "name": person(lob),
                        "covered_position": entry.get("covered_position"),
                        "is_new": int(bool(entry.get("new"))),
                    }
                )
        for e in a.get("government_entities") or []:
            if e.get("id") is not None:
                targets.append({"seq": seq, "entity_id": e["id"], "name": e.get("name")})
        for bill_id, written in bill_mentions(a.get("description"), congress).items():
            bills.append({"seq": seq, "bill_id": bill_id, "written_as": written})
    return {
        "filing": {
            "filing_uuid": f["filing_uuid"],
            "filing_year": int(f["filing_year"]),
            "filing_period": f.get("filing_period"),
            "filing_type": f.get("filing_type"),
            "filing_type_name": f.get("filing_type_display"),
            "registrant_id": registrant.get("id"),
            "registrant_name": registrant.get("name"),
            "registrant_description": registrant.get("description"),
            "client_id": client.get("id"),
            "client_name": client.get("name"),
            "client_description": client.get("general_description"),
            "client_state": client.get("state"),
            "income": money(f.get("income")),
            "expenses": money(f.get("expenses")),
            "termination_date": f.get("termination_date"),
            "posted_at": f["dt_posted"],
            "document_url": f.get("filing_document_url"),
        },
        "activities": activities,
        "lobbyists": lobbyists,
        "targets": targets,
        "bills": bills,
    }


def plain(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return re.findall(r"[a-z]+", TITLES.sub(" ", text.lower()))


def committee_name(text):
    return " ".join(re.findall(r"[A-Z0-9]+", (text or "").upper()))


MEMBER_COMMITTEES = """
SELECT c.name, f.bioguide_id FROM campaign_committees c JOIN member_fec_ids f ON f.fec_id = c.cand_id
UNION
SELECT c.name, f.bioguide_id FROM campaign_candidate_committees l
JOIN campaign_committees c ON c.cycle = l.cycle AND c.cmte_id = l.cmte_id
JOIN member_fec_ids f ON f.fec_id = l.cand_id
"""


def member_index(conn):
    names, committees = {}, {}
    for m in conn.execute("SELECT bioguide_id, first_name, nickname, last_name FROM members WHERE in_office = 1"):
        last = plain(m["last_name"])
        firsts = {w for name in (m["first_name"], m["nickname"]) for w in plain(name)[:1]}
        if last:
            names.setdefault(last[-1], []).append((m["bioguide_id"], firsts))
    for name, bioguide in conn.execute(MEMBER_COMMITTEES):
        committees.setdefault(committee_name(name), set()).add(bioguide)
    return {"names": names, "committees": committees}


def match_member(index, honoree, payee):
    found = index["committees"].get(committee_name(payee), set())
    if len(found) == 1:
        return next(iter(found)), "payee committee"
    for source, text in (("honoree", honoree), ("payee", payee)):
        words = plain(text)
        found = {bio for w in words for bio, firsts in index["names"].get(w, []) if firsts & set(words)}
        if len(found) == 1:
            return found.pop(), f"{source} name"
    return None, None


def parse_contributions(r, index):
    registrant, lobbyist = r.get("registrant") or {}, r.get("lobbyist") or {}
    items = []
    for seq, i in enumerate(r.get("contribution_items") or []):
        bioguide, how = match_member(index, i.get("honoree_name"), i.get("payee_name"))
        items.append(
            {
                "seq": seq,
                "contribution_type": i.get("contribution_type"),
                "contributor": i.get("contributor_name"),
                "payee": i.get("payee_name"),
                "honoree": i.get("honoree_name"),
                "amount": money(i.get("amount")),
                "given_date": i.get("date"),
                "bioguide_id": bioguide,
                "matched_by": how,
            }
        )
    return {
        "report": {
            "filing_uuid": r["filing_uuid"],
            "filing_year": int(r["filing_year"]),
            "filing_period": r.get("filing_period"),
            "filer_type": r.get("filer_type"),
            "registrant_id": registrant.get("id"),
            "registrant_name": registrant.get("name"),
            "lobbyist_id": lobbyist.get("id"),
            "lobbyist_name": person(lobbyist),
            "no_contributions": int(bool(r.get("no_contributions"))),
            "posted_at": r["dt_posted"],
            "document_url": r.get("filing_document_url"),
        },
        "items": items,
    }
