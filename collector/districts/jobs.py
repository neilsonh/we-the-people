import json
from datetime import date
from urllib.parse import quote

from core.db import upsert
from core.fetch import fetch
from core.settings import setting
from districts import census
from districts import endpoints as ep

SOURCE = "api.census.gov"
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
