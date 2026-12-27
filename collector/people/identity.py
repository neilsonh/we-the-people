import uuid

from core.db import now

SHARED = (
    "wikidata",
    "wikipedia",
    "ballotpedia",
    "votesmart",
    "fec",
    "govtrack",
    "opensecrets",
    "icpsr",
    "cspan",
    "maplight",
    "thomas",
    "house_history",
    "google_entity_id",
    "lis",
)
SOURCES = (
    (
        "bioguide",
        "SELECT bioguide_id, full_name FROM members ORDER BY 1",
        "SELECT bioguide_id, kind, value FROM member_links",
    ),
    (
        "openstates",
        "SELECT id, name FROM state_people ORDER BY in_office DESC, id",
        "SELECT id, kind, value FROM state_person_links",
    ),
)


def copy_rows(conn, table, cols, rows):
    with conn.pg.cursor().copy(f"COPY {table} ({', '.join(cols)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


def new_person_id():
    return f"p{uuid.uuid4().hex[:12]}"


def records(conn):
    marks = ", ".join("?" * len(SHARED))
    found = {}
    for scheme, people, links in SOURCES:
        for key, name in conn.execute(people).fetchall():
            found[(scheme, key)] = (name, set())
        for key, kind, value in conn.execute(f"{links} WHERE kind IN ({marks})", SHARED).fetchall():
            found[(scheme, key)][1].add((kind, value))
    return found


def seats(conn):
    return {
        ("openstates", r["id"]): r
        for r in conn.execute(
            "SELECT id, state, chamber, district, name, birth_date, in_office FROM state_people"
        ).fetchall()
    }


def plain(text):
    return " ".join((text or "").casefold().split())


def reissued(new, held):
    if new is None or not held or None in held:
        return False
    if sum(bool(record["in_office"]) for record in (new, *held)) > 1:
        return False
    return any(
        plain(old["name"]) == plain(new["name"])
        and new["chamber"] is not None
        and new["district"] is not None
        and all(old[k] == new[k] for k in ("state", "chamber", "district"))
        and (not old["birth_date"] or not new["birth_date"] or old["birth_date"] == new["birth_date"])
        for old in held
    )


def link_people(conn):
    stamp = now()
    owner = {(s, v): p for s, v, p in conn.execute("SELECT scheme, value, person_id FROM person_ids").fetchall()}
    own, seat = {}, seats(conn)
    for (scheme, value), person in owner.items():
        if scheme in {s for s, _, _ in SOURCES}:
            own.setdefault((person, scheme), []).append(value)
    people, ids, conflicts, names = [], [], [], {}

    def claim(key, person):
        owner[key] = person
        ids.append((key[0], key[1], person, stamp))

    for (scheme, key), (name, outside) in records(conn).items():
        person = owner.get((scheme, key))
        if person is None:
            matches = sorted({owner[i] for i in outside if i in owner})
            held = own.get((matches[0], scheme), []) if len(matches) == 1 else []
            problem = None
            if len(matches) > 1:
                problem = "its IDs belong to more than one person"
            elif held and not reissued(seat.get((scheme, key)), [seat.get((scheme, v)) for v in held]):
                problem = f"that person already has another {scheme} ID"
            if problem:
                conflicts.append((scheme, key, scheme, key, ", ".join(matches), problem))
                if not (seat.get((scheme, key)) or {"in_office": 0})["in_office"]:
                    continue
            person = matches[0] if matches and not problem else new_person_id()
            if problem or not matches:
                people.append((person, name, stamp))
            claim((scheme, key), person)
            own.setdefault((person, scheme), []).append(key)
            if problem:
                continue
        names.setdefault(person, name)
        for i in sorted(outside):
            holder = owner.get(i)
            if holder is None:
                claim(i, person)
            elif holder != person:
                conflicts.append((scheme, key, i[0], i[1], holder, "that ID already belongs to another person"))
    copy_rows(conn, "people", ("person_id", "name", "created_at"), people)
    copy_rows(conn, "person_ids", ("scheme", "value", "person_id", "added_at"), ids)
    stored = dict(conn.execute("SELECT person_id, name FROM people").fetchall())
    renamed = [(n, p) for p, n in names.items() if stored.get(p) != n]
    conn.executemany("UPDATE people SET name = ? WHERE person_id = ?", renamed)
    conn.execute("DELETE FROM person_id_conflicts")
    conn.executemany(
        "INSERT INTO person_id_conflicts (record_scheme, record_id, scheme, value, held_by, reason)"
        " VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING",
        conflicts,
    )
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM people").fetchone()[0]
    return {"people": total, "new_people": len(people), "new_ids": len(ids), "conflicts": len(conflicts)}


def merge_people(conn, old, new):
    found = {
        r[0] for r in conn.execute("SELECT person_id FROM people WHERE person_id IN (?, ?)", (old, new)).fetchall()
    }
    if old == new or found != {old, new}:
        raise ValueError(f"need two different people that exist, got {old} and {new}")
    conn.execute("UPDATE person_ids SET person_id = ? WHERE person_id = ?", (new, old))
    conn.execute("UPDATE person_merges SET new_id = ? WHERE new_id = ?", (new, old))
    conn.execute("INSERT INTO person_merges (old_id, new_id, merged_at) VALUES (?, ?, ?)", (old, new, now()))
    conn.execute("DELETE FROM people WHERE person_id = ?", (old,))
    conn.commit()
