import json
import os
import tempfile
import unittest

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from core.db import connect
from federal.hearings import meetings

MEETING = json.dumps(
    {
        "committeeMeeting": {
            "chamber": "House",
            "congress": 119,
            "eventId": "118616",
            "date": "2025-09-16T14:00:00Z",
            "type": "Hearing",
            "meetingStatus": "Scheduled",
            "title": "  Legislative   Hearing on Air Permitting ",
            "location": {"building": "Rayburn House Office Building", "room": "2123"},
            "committees": [
                {"name": "House Energy and Commerce", "systemCode": "hsif00"},
                {"name": "Environment Subcommittee", "systemCode": "hsif18"},
            ],
            "witnesses": [{"name": "Mr. Clint Woods", "organization": "Indiana DEM", "position": "Commissioner"}],
            "witnessDocuments": [{"documentType": "Witness Statement", "format": "PDF", "url": "https://w.pdf"}],
            "meetingDocuments": [
                {"documentType": "Member Statements", "name": "The Honorable Frank Pallone", "url": "https://m.pdf"}
            ],
            "videos": [{"name": "Hearing video", "url": "https://v"}],
            "hearingTranscript": [
                {"jacketNumber": 61790, "url": "https://api.congress.gov/v3/hearing/119/house/61790"}
            ],
            "relatedItems": {
                "bills": [{"congress": 119, "number": "161", "type": "HR"}],
                "nominations": [
                    {"congress": 119, "number": 1516, "part": "01"},
                    {"congress": 119, "number": 1097, "part": "00"},
                ],
            },
        }
    }
)


class MeetingTests(unittest.TestCase):
    def test_meeting_details(self):
        m = meetings.parse_meeting(MEETING)
        self.assertEqual(
            (m["meeting"]["title"], m["meeting"]["room"], m["meeting"]["transcript_url"][-5:]),
            ("Legislative Hearing on Air Permitting", "2123", "61790"),
        )
        self.assertEqual([c["committee_id"] for c in m["committees"]], ["HSIF", "HSIF18"])
        self.assertEqual(m["witnesses"][0]["organization"], "Indiana DEM")
        self.assertEqual([d["source"] for d in m["documents"]], ["meeting", "witness", "video"])
        self.assertEqual(
            [(i["kind"], i["ref"]) for i in m["items"]],
            [("bill", "hr161-119"), ("nomination", "PN1097"), ("nomination", "PN1516-1")],
        )

    def test_changed_meetings_are_fetched_again(self):
        conn = connect(":memory:")
        listing = json.dumps(
            {
                "committeeMeetings": [
                    {"eventId": 118616, "congress": 119, "chamber": "House", "updateDate": "2026-12-01T00:00:00Z"}
                ]
            }
        )
        meetings.queue(conn, meetings.parse_list(listing)[0])
        meetings.save(conn, "118616", meetings.parse_meeting(MEETING), "2026-12-01T00:00:00Z")
        meetings.save(conn, "118616", meetings.parse_meeting(MEETING), "2026-12-01T00:00:00Z")
        due = (
            "SELECT COUNT(*) FROM committee_meetings WHERE fetched_updated IS NULL OR fetched_updated < listed_updated"
        )
        self.assertEqual(conn.execute(due).fetchone()[0], 0)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM committee_meeting_items").fetchone()[0], 3)
        meetings.queue(conn, meetings.parse_list(listing.replace("2026-12-01", "2026-12-05"))[0])
        self.assertEqual(conn.execute(due).fetchone()[0], 1)
        self.assertEqual(meetings.since(conn), "2026-12-04T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
