import json
import os
import tempfile
import unittest

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from state.districts import jobs, shapes
from testing import Case

LAYERS = json.dumps(
    {
        "layers": [
            {"id": 0, "name": "120th Congressional Districts"},
            {"id": 1, "name": "2026 State Legislative Districts - Upper"},
            {"id": 2, "name": "2026 State Legislative Districts - Lower"},
            {"id": 5, "name": "2026 State Legislative Districts - Upper"},
            {"id": 9, "name": "2024 State Legislative Districts - Upper"},
            {"id": 10, "name": "2024 State Legislative Districts - Lower"},
        ]
    }
)
SQUARE = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}


def feature(fips, field, code, short_name, name):
    return {"properties": {"STATE": fips, field: code, "BASENAME": short_name, "NAME": name}, "geometry": SQUARE}


def page(*features):
    return json.dumps({"features": list(features)})


def answer(url, vintage="January 1, 2026 vintage"):
    if url.endswith("MapServer?f=json"):
        return LAYERS
    if "/query?" not in url:
        return json.dumps({"description": f"2026 State Legislative Districts;  {vintage}"})
    if "%2733%27" not in url:
        return page()
    if "/1/query" in url:
        return page(
            feature("33", "SLDU", "002", "02", "State Senate District 2"),
            feature("33", "SLDU", "ZZZ", "State Senate Districts not defined", "State Senate Districts not defined"),
        )
    return page(feature("33", "SLDL", "512", "Hillsborough 12", "State House District Hillsborough 12"))


def person(conn, id, state, chamber, district, in_office=1):
    conn.execute(
        "INSERT INTO state_people (id, name, state, chamber, district, in_office, seen_at) VALUES (?, ?, ?, ?, ?, ?, 'now')",
        (id, id, state, chamber, district, in_office),
    )


def shape(state, chamber, code, short_name, name):
    return {"state": state, "chamber": chamber, "code": code, "short_name": short_name, "name": name}


class OutlineTests(Case):
    def run_job(self, conn, vintage="January 1, 2026 vintage"):
        self.addCleanup(setattr, jobs, "fetch", jobs.fetch)
        jobs.fetch = lambda conn, source, url, **k: answer(url, vintage)
        return jobs.state_districts_job(conn)

    def test_the_newest_year_is_found_by_name_not_number(self):
        self.assertEqual(shapes.layers(LAYERS), {"upper": 1, "lower": 2})

    def test_an_incomplete_page_is_refused(self):
        with self.assertRaises(ValueError):
            shapes.districts(json.dumps({"features": [], "exceededTransferLimit": True}), "upper")

    def test_outlines_load_without_the_undefined_areas_and_place_each_legislator(self):
        conn = self.seeded()
        person(conn, "ocd-person/1", "NH", "upper", "2")
        person(conn, "ocd-person/2", "NH", "lower", "Hillsborough 12")
        person(conn, "ocd-person/3", "NH", "lower", "Hillsborough 99")
        person(conn, "ocd-person/4", "NH", "upper", "2", in_office=0)
        result = self.run_job(conn)
        self.assertEqual(result, {"lower": 1, "upper": 1, "legislators_placed": 2, "legislators": 3})
        found = conn.execute(
            "SELECT state, chamber, code, short_name, ST_GeometryType(geom) FROM state_district_shapes ORDER BY chamber"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in found],
            [
                ("NH", "lower", "512", "Hillsborough 12", "ST_MultiPolygon"),
                ("NH", "upper", "002", "02", "ST_MultiPolygon"),
            ],
        )
        placed = conn.execute("SELECT person_id, chamber, code FROM state_district_people ORDER BY 1").fetchall()
        self.assertEqual(
            [tuple(r) for r in placed], [("ocd-person/1", "upper", "002"), ("ocd-person/2", "lower", "512")]
        )

    def test_outlines_reload_only_when_census_updates_them_but_people_are_placed_every_time(self):
        conn = self.seeded()
        self.run_job(conn)
        person(conn, "ocd-person/1", "NH", "upper", "2")
        self.assertEqual(
            self.run_job(conn),
            {"lower": "up to date", "upper": "up to date", "legislators_placed": 1, "legislators": 1},
        )
        self.assertEqual(self.run_job(conn, "January 1, 2027 vintage")["upper"], 1)


class PlacingTests(unittest.TestCase):
    def placed(self, people, outlines):
        return {(r["person_id"], r["code"]) for r in shapes.link(people, outlines)}

    def who(self, id, state, chamber, district):
        return {"id": id, "state": state, "chamber": chamber, "district": district}

    def test_numbers_and_punctuation_are_read_the_same_way(self):
        outlines = [
            shape("NH", "lower", "501", "Belknap 01", "State House District Belknap 01"),
            shape("MA", "upper", "D01", "Barnstable-Dukes-Nantucket", "Barnstable-Dukes-Nantucket District"),
            shape("VT", "upper", "CSE", "Chittenden South East", "Chittenden South East Senatorial District"),
            shape("DC", "upper", "001", "1", "Ward 1"),
        ]
        people = [
            self.who("a", "NH", "lower", "Belknap 1"),
            self.who("b", "MA", "upper", "Barnstable, Dukes and Nantucket"),
            self.who("c", "VT", "upper", "Chittenden Southeast"),
            self.who("d", "DC", "legislature", "Ward 1"),
            self.who("e", "DC", "legislature", "At-Large"),
        ]
        self.assertEqual(self.placed(people, outlines), {("a", "501"), ("b", "D01"), ("c", "CSE"), ("d", "001")})

    def test_a_lettered_seat_falls_back_to_its_district_only_when_it_has_no_outline_of_its_own(self):
        outlines = [
            shape("ID", "lower", "010", "10", "State House District 10"),
            shape("MD", "lower", "01A", "1A", "State Legislative Subdistrict 1A"),
            shape("MD", "lower", "001", "1", "State Legislative District 1"),
        ]
        people = [self.who("a", "ID", "lower", "10A"), self.who("b", "MD", "lower", "1A")]
        self.assertEqual(self.placed(people, outlines), {("a", "010"), ("b", "01A")})

    def test_another_states_or_chambers_district_never_matches(self):
        outlines = [shape("NH", "upper", "002", "02", "State Senate District 2")]
        people = [self.who("a", "VT", "upper", "2"), self.who("b", "NH", "lower", "2")]
        self.assertEqual(self.placed(people, outlines), set())


if __name__ == "__main__":
    unittest.main()
