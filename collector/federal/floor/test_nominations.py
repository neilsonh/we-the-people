import json
import os
import tempfile
import unittest

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from core.db import connect
from federal.floor import nominations


def listing(*items, more=False):
    return json.dumps({"nominations": list(items), "pagination": {"next": "x"} if more else {}})


def item(citation, number, part, action_date, action, military=False, updated="2026-12-15T10:00:00Z"):
    return {
        "citation": citation,
        "congress": 119,
        "number": number,
        "partNumber": part,
        "organization": "The Judiciary",
        "nominationType": {"isMilitary": True} if military else {"isCivilian": True},
        "receivedDate": "2026-09-14",
        "latestAction": {"actionDate": action_date, "text": action},
        "updateDate": updated,
    }


CALENDAR = """<Nominations><Congress>119</Congress>
  <Nomination Civilian="Y">
    <NominationDisplayNumber DocumentType="PN" NominationNumber="1272" PartitionNumber="1">PN1272-1</NominationDisplayNumber>
    <ReportingDescription><![CDATA[Samuel D. Adkisson, of Tennessee,
      to be United States District Judge]]></ReportingDescription>
    <ExecutiveCalendarNumber>950</ExecutiveCalendarNumber>
    <Committees><CommitteeReferrals><Committee>
      <CommitteeFullName>Committee on the Judiciary</CommitteeFullName>
    </Committee></CommitteeReferrals></Committees>
  </Nomination>
  <Nomination Civilian="N">
    <NominationDisplayNumber DocumentType="PN" NominationNumber="709" PartitionNumber="4">PN709-4</NominationDisplayNumber>
    <ReportingDescription>

  Brig. Gen. Eric S. Strong, to be Major General</ReportingDescription>
    <ExecutiveCalendarNumber>DESK</ExecutiveCalendarNumber>
    <Committees/>
  </Nomination>
</Nominations>"""


class NominationTests(unittest.TestCase):
    def test_list_rows_keep_part_and_latest_step(self):
        rows, more = nominations.parse_list(
            listing(item("PN1272-1", 1272, "01", "2026-12-14", "Cloture motion presented in Senate."), more=True)
        )
        self.assertTrue(more)
        self.assertEqual(
            {k: rows[0][k] for k in ("citation", "number", "part", "military", "latest_action")},
            {
                "citation": "PN1272-1",
                "number": 1272,
                "part": 1,
                "military": 0,
                "latest_action": "Cloture motion presented in Senate.",
            },
        )

    def test_each_new_step_is_kept_as_history(self):
        conn = connect(":memory:")
        first = item("PN1272-1", 1272, "01", "2026-09-24", "Reported by Committee on the Judiciary.")
        later = item("PN1272-1", 1272, "01", "2026-12-14", "Cloture motion presented in Senate.")
        for text in (listing(first), listing(first), listing(later)):
            nominations.save_list(conn, nominations.parse_list(text)[0])
        steps = conn.execute("SELECT action_date FROM nomination_actions ORDER BY action_date").fetchall()
        self.assertEqual([s[0] for s in steps], ["2026-09-24", "2026-12-14"])
        row = conn.execute("SELECT latest_action FROM nominations").fetchone()
        self.assertEqual(row[0], "Cloture motion presented in Senate.")

    def test_senate_calendar_names_each_nominee(self):
        rows = {r["citation"]: r for r in nominations.parse_calendar(CALENDAR)}
        self.assertEqual(
            rows["PN1272-1"]["description"], "Samuel D. Adkisson, of Tennessee, to be United States District Judge"
        )
        self.assertEqual(
            (rows["PN1272-1"]["calendar_number"], rows["PN1272-1"]["committee"]), ("950", "Committee on the Judiciary")
        )
        self.assertEqual(
            (rows["PN709-4"]["description"], rows["PN709-4"]["committee"]),
            ("Brig. Gen. Eric S. Strong, to be Major General", None),
        )

    def test_nominees_leave_the_calendar_when_the_senate_drops_them(self):
        conn = connect(":memory:")
        rows = nominations.parse_calendar(CALENDAR)
        nominations.save_list(conn, nominations.parse_list(listing(item("PN1272-1", 1272, "01", "2026-12-14", "x")))[0])
        nominations.save_calendar(conn, rows)
        nominations.save_calendar(conn, rows[1:])
        on = dict(conn.execute("SELECT citation, on_calendar FROM nominations").fetchall())
        self.assertEqual(on, {"PN1272-1": 0, "PN709-4": 1})
        self.assertEqual(conn.execute("SELECT number FROM nominations WHERE citation='PN1272-1'").fetchone()[0], 1272)

    def test_next_sync_starts_a_day_before_the_newest_update(self):
        conn = connect(":memory:")
        self.assertIsNone(nominations.since(conn))
        nominations.save_list(conn, nominations.parse_list(listing(item("PN1", 1, "00", "2026-12-01", "x")))[0])
        self.assertEqual(nominations.since(conn), "2026-12-14T10:00:00Z")


if __name__ == "__main__":
    unittest.main()
