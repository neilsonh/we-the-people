import os
import tempfile
import unittest
from datetime import date

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from core.db import connect
from federal.floor import schedule

WEEK = """<floorschedule congress-num="119" week-date="2026-12-14">
  <category type="Items that may be considered under suspension of the rules" sort-order="1">
    <floor-items>
      <floor-item id="1" add-date="2026-12-08T16:48:23.213" remove-date="">
        <legis-num>S. 4009</legis-num>
        <floor-text>Falun Gong Protection Act </floor-text>
        <files><file doc-url="https://www.congress.gov/119/bills/s4009/BILLS-119s4009es.pdf" /></files>
      </floor-item>
      <floor-item id="2" add-date="2026-12-08T16:49:00" remove-date="2026-12-10T09:00:00">
        <legis-num>H.R. 3307 </legis-num>
        <floor-text>Eastern Mediterranean Gateway Act</floor-text>
      </floor-item>
    </floor-items>
  </category>
  <category type="Items that may be considered pursuant to a rule" sort-order="4">
    <floor-items>
      <floor-item id="3" add-date="2026-12-09T10:00:00" remove-date="">
        <legis-num>Senate Amendment to H.R. 4931</legis-num>
        <floor-text>Water Act</floor-text>
      </floor-item>
      <floor-item id="4" add-date="2026-12-09T10:00:00" remove-date="">
        <legis-num>H.J. Res. 231</legis-num>
        <floor-text>Continuing appropriations</floor-text>
      </floor-item>
      <floor-item id="5" add-date="2026-12-09T10:00:00" remove-date="">
        <legis-num>S. ____</legis-num>
        <floor-text>A bill not numbered yet</floor-text>
      </floor-item>
    </floor-items>
  </category>
</floorschedule>"""


SESSIONS = """<CongressSessionDayConvenings Congress="119" FileType="SessionDays" SessionNumber="2">
  <LegislativeDay LegislativeDayDate="2026-12-14T00:00:00-05:00">
    <SessionDay>
      <ConveneDate>2026-12-14T15:00:00-05:00</ConveneDate>
      <AdjournDate>2026-12-14T20:11:00-05:00</AdjournDate>
      <AdjournType>Adjourn</AdjournType>
      <NextConveneDate>2026-12-15T10:00:00-05:00</NextConveneDate>
      <IsNextConveneProforma>N</IsNextConveneProforma>
    </SessionDay>
  </LegislativeDay>
  <LegislativeDay LegislativeDayDate="2026-12-09T00:00:00-05:00">
    <SessionDay>
      <ConveneDate>2026-12-09T10:00:00-05:00</ConveneDate>
      <AdjournType>Recess</AdjournType>
      <NextConveneDate>2026-12-10T10:00:00-05:00</NextConveneDate>
    </SessionDay>
    <SessionDay>
      <ConveneDate>2026-12-10T10:00:00-05:00</ConveneDate>
      <AdjournType>Adjourn</AdjournType>
      <NextConveneDate>2026-12-14T15:00:00-05:00</NextConveneDate>
      <IsNextConveneProforma>Y</IsNextConveneProforma>
    </SessionDay>
  </LegislativeDay>
  <LegislativeDay LegislativeDayDate="2026-12-15T00:00:00-05:00"/>
</CongressSessionDayConvenings>"""


class FloorTests(unittest.TestCase):
    def test_senate_session_days_say_when_it_meets_next(self):
        rows = {r["day"]: r for r in schedule.parse_senate_sessions(SESSIONS)}
        self.assertEqual(sorted(rows), ["2026-12-09", "2026-12-10", "2026-12-14"])
        monday = rows["2026-12-14"]
        self.assertEqual(
            (monday["next_convene"], monday["next_pro_forma"], monday["adjourn_type"]),
            ("2026-12-15T10:00:00-05:00", 0, "Adjourn"),
        )

    def test_a_recess_keeps_one_legislative_day_across_several_sittings(self):
        rows = {r["day"]: r for r in schedule.parse_senate_sessions(SESSIONS)}
        self.assertEqual([rows[d]["legislative_day"] for d in ("2026-12-09", "2026-12-10")], ["2026-12-09"] * 2)
        self.assertEqual((rows["2026-12-09"]["adjourn_type"], rows["2026-12-10"]["next_pro_forma"]), ("Recess", 1))

    def test_house_week_items_are_tied_to_bills(self):
        items = {i["item_id"]: i for i in schedule.parse_house_week(WEEK)}
        self.assertEqual(
            [items[k]["bill_id"] for k in "12345"], ["s4009-119", "hr3307-119", "hr4931-119", "hjres231-119", None]
        )
        self.assertEqual(items["1"]["title"], "Falun Gong Protection Act")
        self.assertEqual(items["1"]["category"], "Items that may be considered under suspension of the rules")
        self.assertEqual(items["1"]["doc_url"], "https://www.congress.gov/119/bills/s4009/BILLS-119s4009es.pdf")
        self.assertEqual((items["1"]["removed"], items["2"]["removed"]), (None, "2026-12-10T09:00:00"))
        self.assertEqual({i["week"] for i in items.values()}, {"2026-12-14"})

    def test_a_week_not_published_yet_has_no_items(self):
        self.assertEqual(schedule.parse_house_week("<!DOCTYPE HTML><HTML><title>File Not Found</title></HTML>"), [])
        self.assertEqual(schedule.parse_house_week(None), [])

    def test_saving_again_updates_an_item(self):
        conn = connect(":memory:")
        schedule.save(conn, schedule.parse_house_week(WEEK))
        schedule.save(
            conn, schedule.parse_house_week(WEEK.replace('remove-date=""', 'remove-date="2026-12-15T08:00:00"', 1))
        )
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM floor_schedule").fetchone()[0], 5)
        self.assertEqual(
            conn.execute("SELECT removed FROM floor_schedule WHERE item_id='1'").fetchone()[0], "2026-12-15T08:00:00"
        )

    def test_weeks_start_on_monday(self):
        self.assertEqual(schedule.week_of(date(2026, 12, 17)), date(2026, 12, 14))
        self.assertEqual(schedule.week_of(date(2026, 12, 14)), date(2026, 12, 14))


if __name__ == "__main__":
    unittest.main()
