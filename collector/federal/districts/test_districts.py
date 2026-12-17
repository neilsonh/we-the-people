import json
import os
import tempfile
import unittest
from datetime import date

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from federal.districts import census, jobs, shapes
from testing import Case

VARIABLES = json.dumps(
    {
        "variables": {
            "DP05_0001E": {"label": "Estimate!!Total population", "concept": "Demographic"},
            "DP03_0062E": {"label": "Estimate!!Median household income", "concept": "Economic"},
            "DP03_0128PE": {"label": "Percent!!Below poverty", "concept": "Economic"},
            "DP03_0062M": {"label": "Margin of error", "concept": "Economic"},
            "NAME": {"label": "Geographic Area Name"},
        }
    }
)


def answer(url):
    if url.endswith("variables.json"):
        return VARIABLES
    if "for=state" in url:
        return json.dumps(
            [
                ["NAME", "DP05_0001E", "DP03_0062E", "DP03_0128PE", "state"],
                ["Utah", "3400000", "91750", "8.1", "49"],
                ["Maryland", "6200000", "98000", "9.2", "24"],
            ]
        )
    return json.dumps(
        [
            ["NAME", "DP05_0001E", "DP03_0062E", "DP03_0128PE", "state", "congressional district"],
            ["District 1, Utah", "846210", "-666666666", "7.5", "49", "01"],
            ["At Large, Maryland", "620000", "100000", "9", "24", "00"],
            ["Not defined, Connecticut", "10", "1", "1", "09", "ZZ"],
        ]
    )


SQUARE = {"type": "Polygon", "coordinates": [[[-112, 40], [-111, 40], [-111, 41], [-112, 41], [-112, 40]]]}
LAYERS = json.dumps(
    {
        "layers": [
            {"id": 0, "name": "120th Congressional Districts"},
            {"id": 8, "name": "119th Congressional Districts"},
            {"id": 12, "name": "116th Congressional Districts"},
            {"id": 9, "name": "2024 State Legislative Districts - Upper"},
        ]
    }
)


def map_answer(url, vintage="January 1, 2025 vintage"):
    if url.endswith("MapServer?f=json"):
        return LAYERS
    if url.endswith("?f=json"):
        return json.dumps({"description": f"Congressional Districts; {vintage}"})
    congress = "120" if "/0/query" in url else "119"
    if "%2749%27" in url:
        features = [
            {"properties": {"STATE": "49", f"CD{congress}": "01", "NAME": "District 1"}, "geometry": SQUARE},
            {"properties": {"STATE": "49", f"CD{congress}": "ZZ", "NAME": "Not defined"}, "geometry": SQUARE},
        ]
    else:
        features = []
    return json.dumps({"type": "FeatureCollection", "features": features})


class DistrictTests(Case):
    def test_only_estimates_and_percents_are_kept_in_batches(self):
        names = census.facts(VARIABLES)
        self.assertEqual(sorted(names), ["DP03_0062E", "DP03_0128PE", "DP05_0001E"])
        self.assertEqual([len(b) for b in census.batches([f"DP02_{i:04d}E" for i in range(100)])], [49, 49, 2])

    def test_members_get_their_district_or_state(self):
        conn = self.seeded()
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        jobs.fetch = lambda conn, source, url, **k: answer(url)
        os.environ["CENSUS_API_KEY"] = "test-key"
        self.addCleanup(os.environ.pop, "CENSUS_API_KEY", None)
        result = jobs.districts_job(conn, today=date(2026, 12, 15))
        self.assertEqual(result, {"year": 2025, "variables": 3, "places": 4})
        facts = {
            r["bioguide_id"]: (r["geo_type"], r["facts"])
            for r in conn.execute("SELECT bioguide_id, geo_type, facts FROM member_census")
        }
        self.assertEqual(facts["A1"], ("district", {"DP05_0001E": 846210, "DP03_0062E": None, "DP03_0128PE": 7.5}))
        self.assertEqual(facts["S1"][0], "state")
        self.assertEqual(jobs.districts_job(conn, today=date(2026, 12, 15)), {"up_to_date": 2025})

    def test_layers_are_found_by_name_not_number(self):
        self.assertEqual(shapes.layers(LAYERS), {120: 0, 119: 8, 116: 12})

    def test_an_incomplete_page_is_refused(self):
        with self.assertRaises(ValueError):
            shapes.districts(json.dumps({"features": [], "exceededTransferLimit": True}), 119)

    def test_outlines_load_per_congress_and_reload_only_when_census_updates_them(self):
        conn = self.seeded()
        conn.execute(
            "INSERT INTO district_shapes (congress, state, district, loaded_at, geom)"
            " VALUES (116, 'UT', 1, 'old', ST_Multi(ST_GeomFromText('POLYGON((0 0,1 0,1 1,0 0))', 4326)))"
        )
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        jobs.fetch = lambda conn, source, url, **k: map_answer(url)
        self.assertEqual(jobs.shapes_job(conn, today=date(2026, 12, 15)), {119: 1, 120: 1})
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM district_shapes WHERE congress = 116").fetchone()[0], 0)
        row = conn.execute(
            "SELECT congress, district, ST_GeometryType(geom), round(ST_Area(geom)::numeric, 1) FROM district_shapes"
            " WHERE congress = 119"
        ).fetchone()
        self.assertEqual(tuple(row), (119, 1, "ST_MultiPolygon", 1.0))
        state = conn.execute("SELECT state, ST_GeometryType(geom) FROM state_shapes WHERE congress = 119").fetchall()
        self.assertEqual([tuple(r) for r in state], [("UT", "ST_MultiPolygon")])
        self.assertEqual(jobs.shapes_job(conn, today=date(2026, 12, 15)), {119: "up to date", 120: "up to date"})
        jobs.fetch = lambda conn, source, url, **k: map_answer(url, "January 1, 2026 vintage")
        self.assertEqual(jobs.shapes_job(conn, today=date(2026, 12, 15)), {119: 1, 120: 1})

    def test_members_get_this_congress_outline(self):
        conn = self.seeded()
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        jobs.fetch = lambda conn, source, url, **k: map_answer(url)
        jobs.shapes_job(conn, today=date(2026, 12, 15))
        congress = conn.execute("SELECT congress_on(CURRENT_DATE)").fetchone()[0]
        found = conn.execute("SELECT bioguide_id, congress FROM member_district_shapes ORDER BY 1").fetchall()
        expected = [(b, congress) for b in ("A1", "B1", "C1", "D1", "E1")] if congress in (119, 120) else []
        self.assertEqual([tuple(r) for r in found], expected)


if __name__ == "__main__":
    unittest.main()
