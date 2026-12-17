from state.people.openstates import blank

CHAMBERS = ("upper", "lower", "legislature")


def homepage(committee):
    links = [*(committee.get("links") or []), *(committee.get("sources") or [])]
    links.sort(key=lambda link: link.get("note") != "homepage")
    return next((blank(link.get("url")) for link in links if blank(link.get("url"))), None)


def committee_row(committee, state, seen_at):
    if committee["chamber"] not in CHAMBERS:
        raise ValueError(f"unknown chamber {committee['chamber']} for {committee['name']}")
    return {
        "id": committee["id"],
        "state": state.upper(),
        "chamber": committee["chamber"],
        "name": committee["name"].strip(),
        "url": homepage(committee),
        "active": 1,
        "seen_at": seen_at,
    }


def seat_rows(committee):
    return [
        {
            "committee_id": committee["id"],
            "position": position,
            "person_id": blank(member.get("person_id")),
            "name": member["name"].strip(),
            "role": " ".join((blank(member.get("role")) or "member").lower().split()),
        }
        for position, member in enumerate(committee.get("members") or [])
    ]


def content(row, seats):
    return row["chamber"], row["name"], row["url"], frozenset((s["person_id"], s["name"], s["role"]) for s in seats)


def committees(records, state, seen_at):
    kept = {}
    for record in sorted(records, key=lambda r: r["id"]):
        row, seats = committee_row(record, state, seen_at), seat_rows(record)
        kept.setdefault(content(row, seats), (row, seats))
    if not kept:
        raise ValueError(f"Open States has no committees for {state}")
    return [row for row, _ in kept.values()], [seat for _, seats in kept.values() for seat in seats]
