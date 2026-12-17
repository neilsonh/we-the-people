import io
import re
import tarfile
from collections import defaultdict
from urllib.parse import unquote

import yaml

JURISDICTIONS = (
    "al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or "
    "pa ri sc sd tn tx ut vt va wa wv wi wy dc pr"
).split()
LEGISLATIVE = ("upper", "lower", "legislature")
PEOPLE = ("legislature", "executive")
COMMITTEES = "committees"
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
TITLES = {"lt_governor": "Lieutenant Governor"}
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
    return str(value if value is not None else "").strip() or None


def read_archive(data):
    people, committees = defaultdict(list), defaultdict(list)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as files:
        for entry in files:
            parts = entry.name.split("/")
            if len(parts) == 5 and parts[1] == "data" and parts[4].endswith(".yml"):
                kind = people if parts[3] in PEOPLE else committees if parts[3] == COMMITTEES else None
                if kind is not None and parts[2] in JURISDICTIONS:
                    kind[parts[2]].append(yaml.load(files.extractfile(entry).read(), LOADER))
    return people, committees


def serving(role, today):
    start, end = blank(role.get("start_date")), blank(role.get("end_date"))
    return (start is None or start <= today) and (end is None or end > today)


def current_role(person, today):
    roles = [r for r in person.get("roles") or [] if serving(r, today)]
    return max(roles, key=lambda r: blank(r.get("start_date")) or "", default=None)


def party(person, today):
    names = [p["name"] for p in person.get("party") or [] if serving(p, today)]
    return blank(names[-1]) if names else None


def title(kind, state):
    if (state.upper(), kind) == ("DC", "governor"):
        return "Mayor"
    return TITLES.get(kind, kind.replace("_", " ").title())


def office(person, kind, field):
    offices = [o for o in person.get("offices") or [] if o.get("classification") == kind]
    return next((blank(o.get(field)) for o in offices if blank(o.get(field))), None)


def person_row(person, role, state, seen_at, today):
    legislator = role["type"] in LEGISLATIVE
    return {
        "id": person["id"],
        "state": state.upper(),
        "chamber": role["type"] if legislator else "executive",
        "district": blank(role.get("district")) if legislator else None,
        "title": None if legislator else title(role["type"], state),
        "name": person["name"].strip(),
        "given_name": blank(person.get("given_name")),
        "family_name": blank(person.get("family_name")),
        "party": party(person, today),
        "gender": blank(person.get("gender")),
        "birth_date": blank(person.get("birth_date")),
        "email": blank(person.get("email")),
        "photo_url": blank(person.get("image")),
        "capitol_address": office(person, "capitol", "address"),
        "capitol_phone": office(person, "capitol", "voice"),
        "district_address": office(person, "district", "address"),
        "district_phone": office(person, "district", "voice"),
        "term_start": blank(role.get("start_date")),
        "term_end": blank(role.get("end_date")),
        "in_office": 1,
        "seen_at": seen_at,
    }


def link_rows(person):
    websites = {blank(x.get("url")) for x in person.get("links") or []} - {None}
    sources = {blank(x.get("url")) for x in person.get("sources") or []} - {None}
    links = {("website", url) for url in websites}
    links |= {found for url in websites | sources if (found := identity(url))}
    links |= {
        (kind, blank(value)) for kind, value in (person.get("ids") or {}).items() if kind in SOCIAL and blank(value)
    }
    return [{"id": person["id"], "kind": kind, "value": value} for kind, value in sorted(links)]


def people(records, state, seen_at, today):
    rows, links = [], []
    for person in records:
        role = current_role(person, today)
        if role:
            rows.append(person_row(person, role, state, seen_at, today))
            links += link_rows(person)
    if not any(r["chamber"] != "executive" for r in rows):
        raise ValueError(f"Open States has no sitting legislators for {state}")
    return rows, links
