import json
import unittest

from core.db import connect
from federal.members import legislators


def person(bioguide, first, last, party, kind="rep", end="2027-01-03", lis=None, state="UT", district=1):
    term = {"type": kind, "start": "2025-01-03", "end": end, "state": state, "party": party}
    if kind == "rep":
        term["district"] = district
    ids = {"bioguide": bioguide} | ({"lis": lis} if lis else {})
    return {
        "id": ids,
        "name": {"first": first, "last": last},
        "bio": {"birthday": "1970-01-01", "gender": "F"},
        "terms": [{"type": kind, "start": "2019-01-03", "end": "2021-01-03", "state": state, "party": party}, term],
    }


def seeded():
    conn = connect(":memory:")
    people = [
        person("A1", "Ann", "Able", "Republican"),
        person("B1", "Bo", "Baker", "Republican"),
        person("C1", "Cy", "Cole", "Democrat"),
        person("D1", "Di", "Dunn", "Democrat"),
        person("E1", "Ed", "Eck", "Democrat"),
        person("S1", "Sue", "Sen", "Democrat", kind="sen", end="2031-01-03", lis="S428", state="MD"),
    ]
    legislators.save_members(conn, json.dumps(people))
    return conn


class Case(unittest.TestCase):
    def seeded(self):
        conn = seeded()
        self.addCleanup(conn.close)
        return conn
