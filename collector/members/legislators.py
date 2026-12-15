import json
from datetime import date

from core.congress import congress_for_year, year_for
from core.db import upsert
from members.endpoints import MEMBER_PHOTO as PHOTO

PARTY = {"Democrat": "D", "Republican": "R", "Independent": "I", "Libertarian": "L"}


def congress_start(today=None):
    year = (today or date.today()).year
    return f"{year_for(congress_for_year(year), 1)}-01-03"


def party_code(name):
    return PARTY.get(name, (name or "?")[:1].upper()) if name else None


def member_rows(people, in_office, since=None):
    since = since or congress_start()
    members, terms = [], []
    for p in people:
        recent = [t for t in p.get("terms", []) if t["end"] >= since]
        if not recent:
            continue
        last = p["terms"][-1]
        name = p["name"]
        bioguide = p["id"]["bioguide"]
        full = name.get("official_full") or " ".join(x for x in (name.get("first"), name.get("last")) if x)
        members.append(
            {
                "bioguide_id": bioguide,
                "lis_id": p["id"].get("lis"),
                "first_name": name.get("first"),
                "last_name": name.get("last"),
                "nickname": name.get("nickname"),
                "full_name": full,
                "birthday": p.get("bio", {}).get("birthday"),
                "gender": p.get("bio", {}).get("gender"),
                "party": party_code(last.get("party")),
                "state": last["state"],
                "district": last.get("district"),
                "chamber": "senate" if last["type"] == "sen" else "house",
                "in_office": int(in_office),
                "photo_url": PHOTO.format(bioguide=bioguide),
            }
        )
        for t in p["terms"]:
            terms.append(
                {
                    "bioguide_id": bioguide,
                    "chamber": "senate" if t["type"] == "sen" else "house",
                    "start_date": t["start"],
                    "end_date": t["end"],
                    "state": t["state"],
                    "district": t.get("district"),
                    "party": party_code(t.get("party")),
                    "how": t.get("how"),
                    "end_type": t.get("end-type"),
                    "senate_class": t.get("class"),
                    "state_rank": t.get("state_rank"),
                    "website": t.get("url"),
                    "contact_form": t.get("contact_form"),
                    "phone": t.get("phone"),
                    "office": t.get("address"),
                }
            )
    return members, terms


def link_rows(people, social):
    found = set()
    pairs = [(p["id"]["bioguide"], k, v) for p in people for k, v in p["id"].items() if k != "bioguide"]
    pairs += [(e["id"].get("bioguide"), k, v) for e in social for k, v in e.get("social", {}).items()]
    for bioguide, kind, value in pairs:
        for one in value if isinstance(value, list) else [value]:
            if bioguide and one not in (None, ""):
                found.add((bioguide, kind, str(one)))
    return [{"bioguide_id": b, "kind": k, "value": v} for b, k, v in sorted(found)]


def committee_rows(committees, membership):
    out, links = [], []
    for c in committees:
        cid = c["thomas_id"]
        out.append({"id": cid, "parent_id": None, "name": c["name"], "chamber": c.get("type"), "url": c.get("url")})
        for sub in c.get("subcommittees", []):
            out.append(
                {
                    "id": cid + sub["thomas_id"],
                    "parent_id": cid,
                    "name": sub["name"],
                    "chamber": c.get("type"),
                    "url": None,
                }
            )
    known = {c["id"] for c in out}
    for cid, people in membership.items():
        if cid not in known:
            continue
        for p in people:
            if p.get("bioguide"):
                links.append(
                    {
                        "committee_id": cid,
                        "bioguide_id": p["bioguide"],
                        "side": p.get("party"),
                        "rank": p.get("rank"),
                        "title": p.get("title"),
                    }
                )
    return out, links


def seat_rows(people):
    rows = []
    for p in people:
        name = p["name"].get("official_full") or " ".join(
            x for x in (p["name"].get("first"), p["name"].get("last")) if x
        )
        for t in p.get("terms", []):
            spans = t.get("party_affiliations") or [{"start": t["start"], "end": t["end"], "party": t.get("party")}]
            for span in spans:
                rows.append(
                    {
                        "bioguide_id": p["id"]["bioguide"],
                        "name": name,
                        "chamber": "senate" if t["type"] == "sen" else "house",
                        "state": t["state"],
                        "district": t.get("district"),
                        "senate_class": t.get("class"),
                        "party": span.get("party"),
                        "start_date": span["start"],
                        "end_date": span["end"],
                        "how": t.get("how"),
                        "end_type": t.get("end-type"),
                    }
                )
    return rows


def save_seat_history(conn, current_json, historical_json):
    rows = seat_rows(json.loads(historical_json) + json.loads(current_json))
    upsert(conn, "seat_history", rows, ["bioguide_id", "chamber", "start_date"])
    return len(rows)


def save_members(conn, current_json, historical_json=None):
    rows, terms = member_rows(json.loads(current_json), True)
    current = {r["bioguide_id"] for r in rows}
    if historical_json:
        old, old_terms = member_rows(json.loads(historical_json), False)
        rows += [r for r in old if r["bioguide_id"] not in current]
        terms += [t for t in old_terms if t["bioguide_id"] not in current]
    else:
        conn.execute(
            f"UPDATE members SET in_office=0 WHERE bioguide_id NOT IN ({', '.join('?' * len(current))})", list(current)
        )
    upsert(conn, "members", rows, ["bioguide_id"])
    upsert(conn, "terms", terms, ["bioguide_id", "start_date"])
    people = json.loads(current_json) + (json.loads(historical_json) if historical_json else [])
    known = {r["bioguide_id"] for r in rows}
    fec = [
        {"bioguide_id": p["id"]["bioguide"], "fec_id": f}
        for p in people
        if p["id"]["bioguide"] in known
        for f in p["id"].get("fec", [])
    ]
    upsert(conn, "member_fec_ids", fec, ["bioguide_id", "fec_id"])
    return len(rows)


def save_links(conn, current_json, social_json):
    people = json.loads(current_json)
    known = {r[0] for r in conn.execute("SELECT bioguide_id FROM members")}
    rows = [r for r in link_rows(people, json.loads(social_json)) if r["bioguide_id"] in known]
    ids = sorted({p["id"]["bioguide"] for p in people})
    conn.execute(f"DELETE FROM member_links WHERE bioguide_id IN ({', '.join('?' * len(ids))})", ids)
    return upsert(conn, "member_links", rows, ["bioguide_id", "kind", "value"])


def save_committees(conn, committees_json, membership_json):
    committees, links = committee_rows(json.loads(committees_json), json.loads(membership_json))
    upsert(conn, "committees", [c for c in committees if c["parent_id"] is None], ["id"])
    upsert(conn, "committees", [c for c in committees if c["parent_id"] is not None], ["id"])
    conn.execute("DELETE FROM committee_members")
    upsert(conn, "committee_members", links, ["committee_id", "bioguide_id"])
    return len(committees), len(links)


def official_photos(page_text):
    data = json.loads(page_text)
    photos = {
        m["bioguideId"]: (m.get("depiction") or {}).get("imageUrl")
        for m in data.get("members", [])
        if m.get("bioguideId")
    }
    return {b: url for b, url in photos.items() if url}, (data.get("pagination") or {}).get("next") is not None


def save_official_photos(conn, photos):
    conn.executemany(
        "UPDATE members SET official_photo_url=? WHERE bioguide_id=?", [(url, b) for b, url in sorted(photos.items())]
    )
    return len(photos)
