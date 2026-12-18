from core.db import now, upsert
from core.fetch import fetch
from state.districts import endpoints as ep
from state.districts import shapes

SOURCE = "tigerweb.geo.census.gov"
DELAY = (0.5, 1.0)


def stored_vintage(conn, chamber):
    row = conn.execute("SELECT MAX(vintage) FROM state_district_shapes WHERE chamber=?", (chamber,)).fetchone()
    return row[0] if row else None


def load_shapes(conn, chamber, layer, label):
    rows = []
    for fips in shapes.FIPS:
        url = ep.TIGERWEB_STATE_DISTRICTS.format(layer=layer, fips=fips, field=shapes.CHAMBERS[chamber])
        rows += shapes.districts(fetch(conn, SOURCE, url, delay=DELAY), chamber)
    if not rows:
        raise ValueError(f"no {chamber} chamber district outlines")
    conn.execute("DELETE FROM state_district_shapes WHERE chamber=?", (chamber,))
    stamp = now()
    for r in rows:
        conn.execute(
            "INSERT INTO state_district_shapes (state, chamber, code, name, short_name, vintage, loaded_at, geom)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ST_Multi(ST_CollectionExtract(ST_MakeValid("
            "ST_SetSRID(ST_GeomFromGeoJSON(?), 4326)), 3)))"
            " ON CONFLICT (state, chamber, code) DO UPDATE SET geom ="
            " ST_Multi(ST_Union(state_district_shapes.geom, excluded.geom))",
            (r["state"], r["chamber"], r["code"], r["name"], r["short_name"], label, stamp, r["geometry"]),
        )
    conn.commit()
    return len(rows)


def link_people(conn):
    people = conn.execute(
        "SELECT id, state, chamber, district FROM state_people"
        " WHERE in_office = 1 AND chamber IN ('upper', 'lower', 'legislature')"
    ).fetchall()
    outlines = conn.execute("SELECT state, chamber, code, name, short_name FROM state_district_shapes").fetchall()
    rows = shapes.link([dict(p) for p in people], [dict(s) for s in outlines])
    conn.execute("DELETE FROM state_district_people")
    upsert(conn, "state_district_people", rows, ["person_id"])
    conn.commit()
    return len(rows), len(people)


def state_districts_job(conn):
    found = shapes.layers(fetch(conn, SOURCE, ep.TIGERWEB_LAYERS, delay=DELAY))
    if set(found) != set(shapes.CHAMBERS):
        raise ValueError("TIGERweb has no state legislative district outlines")
    result = {}
    for chamber, layer in sorted(found.items()):
        label = shapes.vintage(fetch(conn, SOURCE, ep.TIGERWEB_LAYER.format(layer=layer), delay=DELAY))
        if label and label == stored_vintage(conn, chamber):
            result[chamber] = "up to date"
            continue
        result[chamber] = load_shapes(conn, chamber, layer, label)
    linked, people = link_people(conn)
    return result | {"legislators_placed": linked, "legislators": people}
