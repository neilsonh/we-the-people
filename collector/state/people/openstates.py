import csv
import io
import json
import re
from urllib.parse import unquote

JURISDICTIONS = (
    "al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or "
    "pa ri sc sd tn tx ut vt va wa wv wi wy dc pr"
).split()
REQUIRED = {"id", "name", "current_party", "current_district", "current_chamber"}
SOCIAL = ("twitter", "facebook", "instagram", "youtube")
IDENTITIES = (
    ("ballotpedia", re.compile(r"https?://(?:www\.)?ballotpedia\.org/([^?#]+)")),
    ("wikipedia", re.compile(r"https?://en\.wikipedia\.org/wiki/([^?#]+)")),
    ("votesmart", re.compile(r"https?://(?:justfacts\.)?votesmart\.org/candidate/(?:[a-z-]+/)?(\d+)")),
)


def identity(url):
    for kind, pattern in IDENTITIES:
        match = pattern.match(url)
        if match:
            return kind, unquote(match.group(1)).replace("_", " ").strip()
    return None


def blank(value):
    return (value or "").strip() or None


def people(text, state):
    reader = csv.DictReader(io.StringIO(text))
    missing = REQUIRED - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"Open States file for {state} is missing columns: {sorted(missing)}")
    rows = list(reader)
    if not rows:
        raise ValueError(f"Open States file for {state} has no legislators")
    return rows


def person_row(r, state, seen_at):
    return {
        "id": r["id"],
        "state": state.upper(),
        "chamber": blank(r["current_chamber"]),
        "district": blank(r["current_district"]),
        "name": r["name"].strip(),
        "given_name": blank(r.get("given_name")),
        "family_name": blank(r.get("family_name")),
        "party": blank(r["current_party"]),
        "gender": blank(r.get("gender")),
        "birth_date": blank(r.get("birth_date")),
        "email": blank(r.get("email")),
        "photo_url": blank(r.get("image")),
        "capitol_address": blank(r.get("capitol_address")),
        "capitol_phone": blank(r.get("capitol_voice")),
        "district_address": blank(r.get("district_address")),
        "district_phone": blank(r.get("district_voice")),
        "in_office": 1,
        "seen_at": seen_at,
    }


def link_rows(r):
    links = {("website", url.strip()) for url in (r.get("links") or "").split(";") if url.strip()}
    links |= {
        found for url in (r.get("sources") or "").split(";") + [u for _, u in links] if (found := identity(url.strip()))
    }
    links |= {(kind, r[kind].strip()) for kind in SOCIAL if blank(r.get(kind))}
    return [{"id": r["id"], "kind": kind, "value": value.strip()} for kind, value in sorted(links)]


TITLES = {"Lt_Governor": "Lieutenant Governor"}


def title(raw):
    return TITLES.get(raw, (raw or "").replace("_", " ").strip() or None)


def office(offices, kind, field):
    return next((blank(o.get(field)) for o in offices if o.get("classification") == kind and blank(o.get(field))), None)


def executives(page_json, state, seen_at):
    page = json.loads(page_json)
    people, links = [], []
    for p in page.get("results") or []:
        role, offices = p.get("current_role") or {}, p.get("offices") or []
        people.append(
            {
                "id": p["id"],
                "state": state.upper(),
                "chamber": "executive",
                "district": None,
                "title": title(role.get("title")),
                "name": p["name"].strip(),
                "given_name": blank(p.get("given_name")),
                "family_name": blank(p.get("family_name")),
                "party": blank(p.get("party")),
                "gender": blank(p.get("gender")),
                "birth_date": blank(p.get("birth_date")),
                "email": blank(p.get("email")),
                "photo_url": blank(p.get("image")),
                "capitol_address": office(offices, "capitol", "address"),
                "capitol_phone": office(offices, "capitol", "voice"),
                "district_address": office(offices, "district", "address"),
                "district_phone": office(offices, "district", "voice"),
                "in_office": 1,
                "seen_at": seen_at,
            }
        )
        links += [
            {"id": p["id"], "kind": "website", "value": u}
            for u in sorted({blank(x.get("url")) for x in p.get("links") or []} - {None})
        ]
    more = (page.get("pagination") or {}).get("max_page", 1) > (page.get("pagination") or {}).get("page", 1)
    return people, links, more
