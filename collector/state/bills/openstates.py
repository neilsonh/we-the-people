import ast
import csv
import io
import json
import zipfile
from collections import defaultdict

csv.field_size_limit(1 << 30)

CHAMBERS = ("lower", "upper", "legislature")
PASSED = {"lower": "passed_lower_date", "upper": "passed_upper_date", "legislature": "passed_legislature_date"}
MILESTONES = {
    "executive-signature": "signed_date",
    "executive-veto": "vetoed_date",
    "became-law": "became_law_date",
}
MEDIA = ("text/html", "application/pdf")
TABLES = (
    "organizations",
    "bills",
    "bill_abstracts",
    "bill_actions",
    "bill_sources",
    "bill_sponsorships",
    "bill_versions",
    "bill_version_links",
    "bill_documents",
    "bill_document_links",
    "votes",
    "vote_counts",
    "vote_sources",
    "vote_people",
)


def blank(value):
    return (value or "").strip() or None


def session_rows(text, state):
    rows = []
    for s in json.loads(text).get("legislative_sessions") or []:
        files = [d for d in s.get("downloads") or [] if d.get("data_type") == "csv" and d.get("url")]
        rows.append(
            {
                "state": state.upper(),
                "identifier": s["identifier"],
                "name": blank(s.get("name")),
                "classification": blank(s.get("classification")),
                "start_date": blank(s.get("start_date")),
                "end_date": blank(s.get("end_date")),
                "file_url": files[0]["url"] if files else None,
                "file_updated_at": files[0]["updated_at"] if files else None,
            }
        )
    return rows


class Tables:
    def __init__(self, data):
        self.files = zipfile.ZipFile(io.BytesIO(data))
        self.names = {}
        for name in self.files.namelist():
            folder, _, file = name.rpartition("/")
            table = file.removeprefix(folder.replace("/", "_") + "_").removesuffix(".csv")
            if table in TABLES:
                self.names[table] = name
        if "bills" not in self.names:
            raise ValueError("the session file has no bills table")

    def rows(self, table):
        if table not in self.names:
            return
        with self.files.open(self.names[table]) as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8"))

    def all(self, table):
        return list(self.rows(table))


def labels(value):
    return [str(x) for x in ast.literal_eval(value)] if blank(value) else []


def grouped(rows, key):
    found = defaultdict(list)
    for row in rows:
        found[row[key]].append(row)
    return found


def day(value):
    return (blank(value) or "")[:10] or None


def best_link(links):
    links = sorted(links, key=lambda x: MEDIA.index(x["media_type"]) if x["media_type"] in MEDIA else len(MEDIA))
    return (links[0]["url"], blank(links[0]["media_type"])) if links else (None, None)


def action_rows(actions, chambers):
    ordered = sorted(actions, key=lambda a: int(a["order"]))
    return [
        {
            "bill_id": a["bill_id"],
            "seq": seq,
            "action_date": day(a["date"]),
            "chamber": chambers.get(a["organization_id"]),
            "text": a["description"].strip(),
            "classification": ",".join(labels(a["classification"])) or None,
        }
        for seq, a in enumerate(ordered)
    ]


def milestones(actions):
    found = {column: None for column in (*PASSED.values(), *MILESTONES.values())}
    for a in actions:
        kinds = (a["classification"] or "").split(",")
        if "passage" in kinds and a["chamber"] in PASSED:
            found[PASSED[a["chamber"]]] = a["action_date"]
        for kind, column in MILESTONES.items():
            if kind in kinds:
                found[column] = a["action_date"]
    return found


def file_rows(tables, kind, parent, link_parent):
    links = grouped(tables.rows(f"{kind}_links"), link_parent)
    rows = []
    for bill_id, found in grouped(tables.rows(f"{kind}s"), parent).items():
        for seq, item in enumerate(found):
            url, media = best_link(links.get(item["id"], []))
            if url:
                rows.append(
                    {
                        "bill_id": bill_id,
                        "seq": seq,
                        "kind": kind.removeprefix("bill_"),
                        "note": blank(item.get("note")),
                        "version_date": day(item.get("date")),
                        "url": url,
                        "media_type": media,
                    }
                )
    return rows


def session(tables, state, identifier):
    chambers = {o["id"]: o["classification"] for o in tables.rows("organizations") if o["classification"] in CHAMBERS}
    actions = {k: action_rows(v, chambers) for k, v in grouped(tables.rows("bill_actions"), "bill_id").items()}
    sources = grouped(tables.rows("bill_sources"), "bill_id")
    abstracts = {}
    for a in tables.rows("bill_abstracts"):
        if blank(a["abstract"]):
            abstracts.setdefault(a["bill_id"], a)
    bills = []
    for b in tables.rows("bills"):
        mine = actions.get(b["id"], [])
        dated = [a for a in mine if a["action_date"]]
        bills.append(
            {
                "id": b["id"],
                "state": state.upper(),
                "session": identifier,
                "identifier": b["identifier"].strip(),
                "title": b["title"].strip(),
                "chamber": b["organization_classification"] if b["organization_classification"] in CHAMBERS else None,
                "kind": ",".join(labels(b["classification"])) or None,
                "subjects": "; ".join(labels(b["subject"])) or None,
                "abstract": blank(abstracts.get(b["id"], {}).get("abstract")),
                "abstract_note": blank(abstracts.get(b["id"], {}).get("note")),
                "first_action_date": min((a["action_date"] for a in dated), default=None),
                "latest_action_date": dated[-1]["action_date"] if dated else None,
                "latest_action": dated[-1]["text"] if dated else None,
                **milestones(mine),
                "url": next((blank(s["url"]) for s in sources.get(b["id"], []) if blank(s["url"])), None),
            }
        )
    known = {b["id"] for b in bills}
    sponsors = [
        {
            "bill_id": bill_id,
            "seq": seq,
            "name": s["name"].strip(),
            "person_id": blank(s["person_id"]),
            "is_primary": int(s["primary"] == "True"),
            "classification": blank(s["classification"]),
        }
        for bill_id, found in grouped(tables.rows("bill_sponsorships"), "bill_id").items()
        for seq, s in enumerate(found)
    ]
    counts = grouped(tables.rows("vote_counts"), "vote_event_id")
    vote_sources = grouped(tables.rows("vote_sources"), "vote_event_id")
    votes = []
    for v in tables.rows("votes"):
        tally = defaultdict(int)
        for c in counts.get(v["id"], []):
            tally[c["option"] if c["option"] in ("yes", "no") else "other"] += int(c["value"] or 0)
        votes.append(
            {
                "id": v["id"],
                "state": state.upper(),
                "session": identifier,
                "bill_id": v["bill_id"] if v["bill_id"] in known else None,
                "chamber": chambers.get(v["organization_id"]),
                "vote_date": day(v["start_date"]),
                "motion": blank(v["motion_text"]),
                "result": blank(v["result"]),
                "yes": tally["yes"] if counts.get(v["id"]) else None,
                "no": tally["no"] if counts.get(v["id"]) else None,
                "other": tally["other"] if counts.get(v["id"]) else None,
                "url": next((blank(s["url"]) for s in vote_sources.get(v["id"], []) if blank(s["url"])), None),
            }
        )
    return {
        "state_bills": bills,
        "state_bill_sponsors": [s for s in sponsors if s["bill_id"] in known],
        "state_bill_actions": [a for found in actions.values() for a in found if a["bill_id"] in known],
        "state_bill_versions": [
            r
            for r in file_rows(tables, "bill_version", "bill_id", "version_id")
            + file_rows(tables, "bill_document", "bill_id", "document_id")
            if r["bill_id"] in known
        ],
        "state_votes": votes,
    }


def vote_people(tables, numbers):
    seen = defaultdict(int)
    for p in tables.rows("vote_people"):
        vote_id = p["vote_event_id"]
        if vote_id not in numbers:
            continue
        seen[vote_id] += 1
        yield {
            "vote_no": numbers[vote_id],
            "seq": seen[vote_id],
            "person_id": blank(p["voter_id"]),
            "name": p["voter_name"].strip(),
            "option": p["option"].strip(),
        }
