import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime

from core.db import upsert
from federal.bills.endpoints import CONGRESS_GOV_BILL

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


def record_text(markup):
    text = re.sub(r"^.*?www\.gpo\.gov\s*(</a>)?\s*\]", "", markup or "", flags=re.S)
    text = re.sub(r"\[Page [A-Z]?\d+\]", "", text)
    return plain(text) or None


def text_version(url):
    m = re.search(r"BILLS-\d+[a-z]+\d+([a-z]+)\.xml$", url or "")
    return m.group(1) if m else None


def parse_links(bill):
    estimates = [
        {
            "url": t(e, "url"),
            "pub_date": t(e, "pubDate"),
            "title": t(e, "title"),
            "description": t(e, "description"),
        }
        for e in bill.findall("cboCostEstimates/item")
        if t(e, "url")
    ]
    reports = sorted({t(r, "citation") for r in bill.findall("committeeReports/committeeReport") if t(r, "citation")})
    texts = []
    for v in bill.findall("textVersions/item"):
        url = next(
            (
                t(f, "url")
                for f in v.findall("formats/item")
                if (t(f, "url") or "").endswith(".xml") and "/xml/" in t(f, "url")
            ),
            None,
        )
        if url and text_version(url):
            texts.append(
                {"version": text_version(url), "version_name": t(v, "type"), "version_date": t(v, "date"), "url": url}
            )
    return {
        "estimates": estimates,
        "reports": reports,
        "texts": texts,
        "related": parse_related(bill),
        "amendments": parse_amendments(bill),
    }


def parse_related(bill):
    return sorted(
        {
            (bill_id_of(r), t(d, "type"))
            for r in bill.findall("relatedBills/item")
            for d in r.findall("relationshipDetails/item")
            if bill_id_of(r) and t(d, "type")
        }
    )


def amendment_id(el):
    kind, number, congress = t(el, "type"), t(el, "number"), t(el, "congress")
    return f"{kind.lower()}{int(number)}-{congress}" if kind and number and congress else None


def bill_id_of(el):
    if el is None:
        return None
    kind, number, congress = t(el, "type"), t(el, "number"), t(el, "congress")
    return f"{kind.lower()}{int(number)}-{congress}" if kind and number and congress else None


def roll_call_id(vote):
    chamber, congress, session, number = (t(vote, k) for k in ("chamber", "congress", "sessionNumber", "rollNumber"))
    if not (chamber and congress and session and number):
        return None
    return f"{chamber[0].lower()}{congress}-{session}-{int(number)}"


def parse_amendments(bill):
    out = []
    for a in bill.findall("amendments/amendment"):
        aid = amendment_id(a)
        if not aid:
            continue
        sponsor = a.find("sponsors/item")
        behalf = a.find("onBehalfOfSponsor/item")
        latest = a.find("latestAction")
        actions = []
        for item in a.findall("actions/actions/item"):
            if not t(item, "actionDate"):
                continue
            vote = item.find("recordedVotes/recordedVote")
            actions.append(
                {
                    "action_date": t(item, "actionDate"),
                    "action_code": t(item, "actionCode"),
                    "action_type": t(item, "type"),
                    "chamber": chamber_of(t(item, "sourceSystem/name")),
                    "text": t(item, "text"),
                    "roll_call_id": roll_call_id(vote) if vote is not None else None,
                }
            )
        out.append(
            {
                "row": {
                    "id": aid,
                    "congress": int(t(a, "congress")),
                    "amendment_type": t(a, "type").lower(),
                    "number": int(t(a, "number")),
                    "chamber": (t(a, "chamber") or "").lower() or None,
                    "bill_id": bill_id_of(a.find("amendedBill")),
                    "amends_amendment_id": amendment_id(a.find("amendedAmendment"))
                    if a.find("amendedAmendment") is not None
                    else None,
                    "purpose": t(a, "purpose"),
                    "description": t(a, "description"),
                    "sponsor_id": t(sponsor, "bioguideId") if sponsor is not None else None,
                    "sponsor_name": t(sponsor, "fullName") or t(sponsor, "name") if sponsor is not None else None,
                    "on_behalf_of_id": t(behalf, "bioguideId") if behalf is not None else None,
                    "submitted_date": (t(a, "submittedDate") or "")[:10] or None,
                    "proposed_date": (t(a, "proposedDate") or "")[:10] or None,
                    "latest_action_date": t(latest, "actionDate") if latest is not None else None,
                    "latest_action": t(latest, "text") if latest is not None else None,
                    "updated": t(a, "updateDate"),
                },
                "cosponsors": [
                    {
                        "bioguide_id": t(c, "bioguideId"),
                        "is_original": int(t(c, "isOriginalCosponsor") == "True"),
                        "sponsored_date": t(c, "sponsorshipDate"),
                        "withdrawn_date": t(c, "sponsorshipWithdrawnDate"),
                    }
                    for c in a.findall("cosponsors/item")
                    if t(c, "bioguideId")
                ],
                "actions": actions,
            }
        )
    return out


def chamber_of(source):
    s = (source or "").lower()
    return "house" if "house" in s else "senate" if "senate" in s else None


def current_short_title(bill):
    titles = [(t(i, "titleType") or "", t(i, "title")) for i in bill.findall("titles/item")]
    shorts = [
        title for kind, title in titles if kind.startswith("Short Title") and "for portions of" not in kind and title
    ]
    display = next((title for kind, title in titles if kind == "Display Title"), None)
    if display in shorts:
        return display
    return shorts[0] if shorts else None


def current_official_title(bill):
    titles = [(t(i, "titleType") or "", t(i, "title")) for i in bill.findall("titles/item")]
    official = [(kind, title) for kind, title in titles if kind.startswith("Official Title") and title]
    stages = ("as Enacted", "as Agreed to by House and Senate", "as Amended by", "from EH")
    for stage in stages:
        for kind, title in official:
            if stage in kind:
                return title
    return official[0][1] if official else None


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
        "official_title": current_official_title(bill),
        "sponsor_id": t(sponsor, "bioguideId") if sponsor is not None else None,
        "introduced_date": t(bill, "introducedDate"),
        "policy_area": t(bill, "policyArea/name"),
        "latest_action_date": t(bill, "latestAction/actionDate"),
        "latest_action": t(bill, "latestAction/text"),
        "law_number": t(bill, "laws/item/number"),
        "authority_statement": record_text(t(bill, "constitutionalAuthorityStatementText")),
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
    return row, actions, summaries, cosponsors, parse_links(bill)


def save(conn, parsed, modified, at):
    row, actions, summaries, cosponsors, links = parsed
    row = row | {"source_modified": modified, "updated_at": at}
    cols = list(row)
    conn.execute(
        f"INSERT INTO bills ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) ON CONFLICT (id) DO UPDATE SET "
        + ", ".join(f"{c}=excluded.{c}" for c in cols if c != "id"),
        [row[c] for c in cols],
    )
    for table in ("bill_actions", "bill_summaries", "bill_cosponsors", "bill_cost_estimates", "bill_reports"):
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
        "INSERT INTO bill_summaries (bill_id, version_code, action_date, action_desc, text)"
        " VALUES (?, ?, ?, ?, ?) ON CONFLICT (bill_id, version_code) DO UPDATE SET action_date=excluded.action_date,"
        " action_desc=excluded.action_desc, text=excluded.text",
        [(row["id"], s["version_code"], s["action_date"], s["action_desc"], s["text"]) for s in summaries],
    )
    upsert(conn, "bill_cosponsors", [{"bill_id": row["id"], **c} for c in cosponsors], ["bill_id", "bioguide_id"])
    save_links(conn, row["id"], links)


def save_related(conn, bill_id, related):
    conn.execute("DELETE FROM bill_related WHERE bill_id=?", (bill_id,))
    upsert(
        conn,
        "bill_related",
        [{"bill_id": bill_id, "related_id": other, "relationship": kind} for other, kind in related],
        ["bill_id", "related_id", "relationship"],
    )


def save_links(conn, bill_id, links):
    conn.execute("DELETE FROM bill_cost_estimates WHERE bill_id=?", (bill_id,))
    conn.execute("DELETE FROM bill_reports WHERE bill_id=?", (bill_id,))
    upsert(conn, "bill_cost_estimates", [{"bill_id": bill_id, **e} for e in links["estimates"]], ["bill_id", "url"])
    upsert(
        conn, "bill_reports", [{"bill_id": bill_id, "citation": c} for c in links["reports"]], ["bill_id", "citation"]
    )
    conn.executemany(
        "INSERT INTO bill_text_versions (bill_id, version, version_name, version_date, url) VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT(bill_id, version) DO UPDATE SET version_name=excluded.version_name,"
        " version_date=excluded.version_date, url=excluded.url",
        [(bill_id, v["version"], v["version_name"], v["version_date"], v["url"]) for v in links["texts"]],
    )
    save_related(conn, bill_id, links.get("related", []))
    save_amendments(conn, links.get("amendments", []))


def save_amendments(conn, amendments):
    for a in amendments:
        aid = a["row"]["id"]
        upsert(conn, "bill_amendments", [a["row"]], ["id"])
        conn.execute("DELETE FROM bill_amendment_cosponsors WHERE amendment_id=?", (aid,))
        conn.execute("DELETE FROM bill_amendment_actions WHERE amendment_id=?", (aid,))
        upsert(
            conn,
            "bill_amendment_cosponsors",
            [{"amendment_id": aid, **c} for c in a["cosponsors"]],
            ["amendment_id", "bioguide_id"],
        )
        conn.executemany(
            "INSERT INTO bill_amendment_actions (amendment_id, seq, action_date, action_code, action_type, chamber, text,"
            " roll_call_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    aid,
                    i,
                    x["action_date"],
                    x["action_code"],
                    x["action_type"],
                    x["chamber"],
                    x["text"],
                    x["roll_call_id"],
                )
                for i, x in enumerate(a["actions"])
            ],
        )
