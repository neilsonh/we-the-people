import json
import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from core.db import connect
from federal.why import bill_text, record, reports

BILL_TEXT = """<?xml version="1.0"?>
<!DOCTYPE bill PUBLIC "-//US Congress//DTDs/bill.dtd//EN" "bill.dtd">
<bill><legis-body>
<section><enum>1.</enum><header>Short title</header><text>This Act may be cited as the Test Act.</text></section>
<section><enum>2.</enum><header>Findings</header><text>Congress finds the following:</text>
<paragraph><enum>(1)</enum><text>Wildfires are getting worse.</text></paragraph>
<paragraph><enum>(2)</enum><text>Crews need better radios.</text></paragraph></section>
<title><enum>I</enum><header>Radios</header>
<section><enum>101.</enum><header>Purposes</header><text>The purpose of this title is to buy radios.</text></section>
<section><enum>102.</enum><header>Amendment</header><text>Section 5 is amended to read:</text>
<quoted-block><section><enum>5.</enum><header>Findings</header><text>Old findings being amended.</text></section></quoted-block>
</section></title>
<section><enum>3.</enum><header>Use of funds for purposes of training</header><text>Funds may be used.</text></section>
</legis-body></bill>"""

RESOLUTION_TEXT = """<resolution><preamble>
<whereas><text>Whereas the hippo was beloved; and</text></whereas>
<whereas><text>Whereas the zoo grieves: Now, therefore, be it</text></whereas>
</preamble><resolution-body><section><text>That the House honors the hippo.</text></section></resolution-body></resolution>"""


class BillTextTests(unittest.TestCase):
    def test_findings_and_purposes_but_not_amended_law_or_lookalike_headings(self):
        found = bill_text.parse_purposes(BILL_TEXT)
        self.assertEqual([h for h, _ in found], ["Findings", "Purposes"])
        self.assertEqual(
            found[0][1],
            "Congress finds the following:\n(1) Wildfires are getting worse.\n(2) Crews need better radios.",
        )

    def test_resolution_preamble_is_its_why(self):
        self.assertEqual(
            bill_text.parse_purposes(RESOLUTION_TEXT),
            [("Preamble", "Whereas the hippo was beloved; and\nWhereas the zoo grieves: Now, therefore, be it")],
        )

    def test_reads_only_the_newest_text_of_each_bill(self):
        conn = connect(":memory:")
        conn.execute(
            "INSERT INTO bills (id, congress, bill_type, number, latest_action_date, updated_at)"
            " VALUES ('hr1-119', 119, 'hr', 1, '2026-12-01', 'now')"
        )
        conn.executemany(
            "INSERT INTO bill_text_versions (bill_id, version, version_date, url) VALUES ('hr1-119', ?, ?, ?)",
            [("ih", "2025-01-01", "u-ih"), ("eh", "2025-06-01", "u-eh"), ("enr", None, "u-enr")],
        )
        self.assertEqual([r["version"] for r in bill_text.pending(conn, 10)], ["enr"])
        bill_text.save(conn, "hr1-119", "enr", [("Findings", "x")])
        self.assertEqual(bill_text.pending(conn, 10), [])


class ReportTests(unittest.TestCase):
    def test_report_citations(self):
        self.assertEqual(reports.location("H. Rept. 119-599"), ("CRPT-119hrpt599", 1))
        self.assertEqual(reports.location("S. Rept. 119-50"), ("CRPT-119srpt50", 1))
        self.assertEqual(reports.location("H. Rept. 119-269,Part 2"), ("CRPT-119hrpt269", 2))
        self.assertIsNone(reports.location("S. Rept. 119-9,Errata"))

    def test_only_files_the_source_lists_are_used(self):
        def listing(*files):
            return json.dumps({"granules": [{"granuleId": f} for f in files]})

        split = listing("CRPT-119hrpt108-pt1", "CRPT-119hrpt108-pt2")
        self.assertEqual(reports.published_file(split, "CRPT-119hrpt108", 1), "CRPT-119hrpt108-pt1")
        self.assertEqual(reports.published_file(split, "CRPT-119hrpt108", 2), "CRPT-119hrpt108-pt2")
        whole = listing("CRPT-119srpt39", "CRPT-119srpt39err-ERRATA")
        self.assertEqual(reports.published_file(whole, "CRPT-119srpt39", 1), "CRPT-119srpt39")
        self.assertIsNone(reports.published_file(whole, "CRPT-119srpt39", 2))
        self.assertIsNone(reports.published_file(listing(), "CRPT-119srpt169", 1))

    def test_an_unpublished_report_is_missing_and_never_downloaded(self):
        conn = connect(":memory:")
        self.addCleanup(conn.close)
        conn.execute("INSERT INTO committee_reports (citation) VALUES ('S. Rept. 119-169')")
        asked = []

        def answer(conn, source, url, **kwargs):
            asked.append(source)
            return json.dumps({"granules": []})

        with mock.patch.object(reports, "fetch", answer):
            result = reports.sync(conn, "key", float("inf"), 10, lambda: 0)
        self.assertEqual(result, {"saved": 0, "missing": 1, "unsupported": 0})
        self.assertEqual(asked, ["api.govinfo.gov"])
        self.assertEqual(reports.pending(conn, 10), [])

    def test_report_text_is_kept_whole(self):
        markup = "<html><body><pre>\n                     PURPOSE OF THE BILL\n\n  To protect &amp; serve.   \n</pre></body></html>"
        self.assertEqual(reports.plain(markup), "PURPOSE OF THE BILL\n\n  To protect & serve.")


class RecordTests(unittest.TestCase):
    def test_remarks_citations_are_queued_from_bill_actions(self):
        conn = connect(":memory:")
        conn.execute(
            "INSERT INTO bills (id, congress, bill_type, number, updated_at) VALUES ('s5841-119', 119, 's', 5841, 'now')"
        )
        conn.executemany(
            "INSERT INTO bill_actions (bill_id, seq, action_date, text) VALUES ('s5841-119', ?, '2026-12-02', ?)",
            [
                (0, "Read twice and referred. (Sponsor introductory remarks on measure: CR S5927)"),
                (1, "Sponsor introductory remarks on measure. (CR H6488)"),
                (2, "Referred to committee."),
            ],
        )
        record.queue(conn)
        pages = [r["page"] for r in conn.execute("SELECT page FROM record_remarks ORDER BY page")]
        self.assertEqual(pages, ["H6488", "S5927"])

    def test_every_speaker_on_a_statement_is_saved(self):
        conn = connect(":memory:")
        self.addCleanup(conn.close)
        conn.execute(
            "INSERT INTO bills (id, congress, bill_type, number, sponsor_id, updated_at)"
            " VALUES ('s5841-119', 119, 's', 5841, 'T000476', 'now')"
        )
        conn.execute("INSERT INTO record_remarks (bill_id, day, page) VALUES ('s5841-119', '2026-12-02', 'S5927')")
        granule = "CREC-2026-12-02-pt1-PgS5927"
        summary = {
            "references": [
                {"collectionCode": "BILLS", "contents": [{"number": "5841", "congress": "119", "type": "S"}]}
            ],
            "members": [{"bioGuideId": "T000476"}, {"bioGuideId": "D000563"}],
        }

        def answer(conn, source, url, **kwargs):
            if "/granules?" in url or url.endswith("/granules"):
                return json.dumps({"granules": [{"granuleId": granule, "title": "Test Act"}]})
            if url.endswith("/summary"):
                return json.dumps(summary)
            return "<html><body><pre>Mr. President, the Test Act.</pre></body></html>"

        with mock.patch.object(record, "fetch", answer), mock.patch.object(record, "queue"):
            result = record.sync(conn, "key", float("inf"), 10, lambda: 0)
        self.assertEqual(result["statements"], 1)
        speakers = [r[0] for r in conn.execute("SELECT bioguide_id FROM bill_statement_speakers ORDER BY 1")]
        self.assertEqual(speakers, ["D000563", "T000476"])

    def test_granules_on_a_page_and_bill_matching(self):
        granules = [{"granuleId": f"CREC-2026-12-02-pt1-PgS{p}"} for p in ("5927", "5927-2", "59271", "5926-3")]
        self.assertEqual([g["granuleId"][-7:] for g in record.on_page(granules, "S5927")], ["PgS5927", "S5927-2"])
        summary = json.loads(
            '{"references": [{"collectionCode": "BILLS", "contents": [{"number": "5841", "congress": "119", "type": "S"}]}],'
            ' "members": [{"bioGuideId": "T000476", "role": "SPEAKING"}]}'
        )
        self.assertTrue(record.mentions(summary, "s5841-119"))
        self.assertFalse(record.mentions(summary, "sres5841-119"))
        self.assertEqual(record.speakers(summary), ["T000476"])

    def test_a_speech_naming_the_bill_wins_then_the_sponsors_only_speech_on_the_page(self):
        naming = {
            "references": [
                {"collectionCode": "BILLS", "contents": [{"number": "9", "congress": "119", "type": "HRES"}]}
            ]
        }
        sponsor = {"members": [{"bioGuideId": "L1"}]}
        other = {"members": [{"bioGuideId": "Z9"}]}
        pick = lambda summaries: [(g, how) for g, _, how in record.matches(summaries, "hres9-119", "L1")]
        self.assertEqual(pick([("a", other), ("b", naming), ("c", sponsor)]), [("b", "names_bill")])
        self.assertEqual(pick([("a", other), ("c", sponsor)]), [("c", "sponsor_on_page")])
        self.assertEqual(pick([("c", sponsor), ("d", sponsor)]), [])
        self.assertEqual(pick([("a", other)]), [])


if __name__ == "__main__":
    unittest.main()
