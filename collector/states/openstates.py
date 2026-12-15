import csv
import io

JURISDICTIONS = (
    "al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or "
    "pa ri sc sd tn tx ut vt va wa wv wi wy dc pr"
).split()
REQUIRED = {"id", "name", "current_party", "current_district", "current_chamber"}
SOCIAL = ("twitter", "facebook", "instagram", "youtube")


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
    links = {("website", url) for url in (r.get("links") or "").split(";") if url.strip()}
    links |= {(kind, r[kind].strip()) for kind in SOCIAL if blank(r.get(kind))}
    return [{"id": r["id"], "kind": kind, "value": value.strip()} for kind, value in sorted(links)]
