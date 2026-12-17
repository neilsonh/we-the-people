import json
from datetime import date
from urllib.parse import quote

from core.congress import congress_for_year
from core.db import now, upsert
from core.fetch import fetch
from core.settings import setting
from federal.districts import census, shapes
from federal.districts import endpoints as ep

SOURCE = "api.census.gov"
MAP_SOURCE = "tigerweb.geo.census.gov"
DELAY = (0.5, 1.0)
GEOGRAPHIES = {"district": "congressional district:*", "state": "state:*"}


def query(year, names, geo_type, key):
    return (
        ep.CENSUS_PROFILE.format(year=year)
        + f"?get=NAME,{','.join(names)}&for={quote(GEOGRAPHIES[geo_type])}&key={key}"
    )


def newest_year(conn, today, key):
    for year in range(today.year - 1, today.year - 4, -1):
        probe = query(year, ["DP05_0001E"], "state", key)
        if fetch(conn, SOURCE, probe, delay=DELAY, missing_ok=True) is not None:
            return year
    return None


def have(conn, year):
    return conn.execute("SELECT COUNT(*) FROM census_profiles WHERE year=?", (year,)).fetchone()[0] > 0


def load_year(conn, year, key):
    variables = census.facts(fetch(conn, SOURCE, ep.CENSUS_PROFILE_VARIABLES.format(year=year), delay=DELAY))
    profiles = {}
    for geo_type in GEOGRAPHIES:
        for names in census.batches(variables):
            census.merge(profiles, geo_type, fetch(conn, SOURCE, query(year, names, geo_type, key), delay=DELAY))
    upsert(
        conn,
        "census_variables",
        [{"year": year, "variable": n, **v} for n, v in variables.items()],
        ["year", "variable"],
    )
    upsert(
        conn,
        "census_profiles",
        [
            {"year": year, "geo_type": g, "state": s, "district": d, "name": p["name"], "facts": json.dumps(p["facts"])}
            for (g, s, d), p in sorted(profiles.items())
        ],
        ["year", "geo_type", "state", "district"],
    )
    conn.commit()
    return {"year": year, "variables": len(variables), "places": len(profiles)}


def districts_job(conn, today=None):
    key = setting("CENSUS_API_KEY")
    if not key:
        return {"skipped": "no CENSUS_API_KEY"}
    year = newest_year(conn, today or date.today(), key)
    if year is None:
        return {"skipped": "no ACS 5-year profile found"}
    if have(conn, year):
        return {"up_to_date": year}
    return load_year(conn, year, key)


def stored_vintage(conn, congress):
    row = conn.execute("SELECT MAX(vintage) FROM district_shapes WHERE congress=?", (congress,)).fetchone()
    return row[0] if row else None


def load_shapes(conn, congress, layer, label):
    rows = []
    for fips in census.STATES:
        url = ep.TIGERWEB_DISTRICTS.format(layer=layer, fips=fips, congress=congress)
        rows += shapes.districts(fetch(conn, MAP_SOURCE, url, delay=DELAY), congress)
    if not rows:
        raise ValueError(f"no district outlines for the {congress}th Congress")
    conn.execute("DELETE FROM district_shapes WHERE congress=?", (congress,))
    stamp = now()
    for r in rows:
        conn.execute(
            "INSERT INTO district_shapes (congress, state, district, name, vintage, loaded_at, geom)"
            " VALUES (?, ?, ?, ?, ?, ?, ST_Multi(ST_CollectionExtract(ST_MakeValid("
            "ST_SetSRID(ST_GeomFromGeoJSON(?), 4326)), 3)))"
            " ON CONFLICT (congress, state, district) DO UPDATE SET geom ="
            " ST_Multi(ST_Union(district_shapes.geom, excluded.geom))",
            (congress, r["state"], r["district"], r["name"], label, stamp, r["geometry"]),
        )
    conn.commit()
    return len(rows)


def shapes_job(conn, today=None):
    current = congress_for_year((today or date.today()).year)
    found = shapes.layers(fetch(conn, MAP_SOURCE, ep.TIGERWEB_LAYERS, delay=DELAY))
    wanted = {c: layer for c, layer in found.items() if c in (current, current + 1)}
    if current not in wanted:
        raise ValueError(f"TIGERweb has no outlines for the {current}th Congress")
    conn.execute("DELETE FROM district_shapes WHERE congress < ?", (current,))
    conn.commit()
    result = {}
    for congress, layer in sorted(wanted.items()):
        label = shapes.vintage(fetch(conn, MAP_SOURCE, f"{ep.TIGERWEB_LEGISLATIVE}/{layer}?f=json", delay=DELAY))
        if label and label == stored_vintage(conn, congress):
            result[congress] = "up to date"
            continue
        result[congress] = load_shapes(conn, congress, layer, label)
    if any(value != "up to date" for value in result.values()):
        conn.execute("REFRESH MATERIALIZED VIEW state_shapes")
        conn.commit()
    return result
