import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from districts import census, jobs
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


if __name__ == "__main__":
    unittest.main()
