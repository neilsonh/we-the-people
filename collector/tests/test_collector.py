import json
import os
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

os.environ["WE_THE_PEOPLE_DATA"] = tempfile.mkdtemp()
os.environ.pop("CONGRESS_API_KEY", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bills
import congress_api
import db
import fetch
import members
import run
import sync
import trades
import votes
from db import connect

from house_disclosures import Filing, Trade

HOUSE = """<?xml version="1.0" encoding="utf-8"?>
<rollcall-vote><vote-metadata><congress>119</congress><session>2nd</session><rollcall-num>93</rollcall-num>
<legis-num>H R 556</legis-num><vote-question>On Passage</vote-question><vote-type>RECORDED VOTE</vote-type>
<vote-result>Passed</vote-result><action-date>18-Mar-2026</action-date><action-time time-etz="17:21">5:21 PM</action-time>
<vote-desc>Protecting Access for Hunters and Anglers Act</vote-desc>
<vote-totals><totals-by-vote><yea-total>2</yea-total><nay-total>1</nay-total><present-total>0</present-total>
<not-voting-total>1</not-voting-total></totals-by-vote></vote-totals></vote-metadata>
<vote-data>
<recorded-vote><legislator name-id="A1" party="R" state="UT">A</legislator><vote>Aye</vote></recorded-vote>
<recorded-vote><legislator name-id="B1" party="R" state="UT">B</legislator><vote>Not Voting</vote></recorded-vote>
<recorded-vote><legislator name-id="C1" party="D" state="CA">C</legislator><vote>Yea</vote></recorded-vote>
<recorded-vote><legislator name-id="D1" party="D" state="CA">D</legislator><vote>No</vote></recorded-vote>
<recorded-vote><legislator name-id="E1" party="D" state="CA">E</legislator><vote>No</vote></recorded-vote>
</vote-data></rollcall-vote>"""

SENATE = """<?xml version="1.0" encoding="UTF-8"?><roll_call_vote><congress>119</congress><session>2</session>
<vote_number>282</vote_number><vote_date>December 1, 2026,  05:00 PM</vote_date>
<vote_question_text>On the Nomination PN1272-7</vote_question_text><question>On the Nomination</question>
<vote_title>Confirmation: Robert E. Long, Jr.</vote_title><majority_requirement>1/2</majority_requirement>
<vote_result>Nomination Confirmed</vote_result>
<document><document_type>PN</document_type><document_number>1272-7</document_number></document>
<amendment><amendment_number/><amendment_to_document_number/></amendment>
<count><yeas>1</yeas><nays>1</nays><present/><absent>0</absent></count>
<members>
<member><party>D</party><state>MD</state><vote_cast>Nay</vote_cast><lis_member_id>S428</lis_member_id></member>
<member><party>R</party><state>IN</state><vote_cast>Yea</vote_cast><lis_member_id>S999</lis_member_id></member>
</members></roll_call_vote>"""

BILL = """<?xml version="1.0"?><billStatus><bill><number>1</number><type>HR</type><congress>119</congress>
<introducedDate>2025-05-20</introducedDate><title>An act to provide for reconciliation</title>
<titles><item><titleType>Short Title(s) as Introduced</titleType><title>One Big Beautiful Bill Act</title></item></titles>
<sponsors><item><bioguideId>A1</bioguideId></item></sponsors>
<cosponsors><item><bioguideId>C1</bioguideId><isOriginalCosponsor>True</isOriginalCosponsor><sponsorshipDate>2025-05-20</sponsorshipDate></item>
<item><bioguideId>B1</bioguideId><isOriginalCosponsor>False</isOriginalCosponsor><sponsorshipWithdrawnDate>2025-06-01</sponsorshipWithdrawnDate></item></cosponsors>
<policyArea><name>Economics and Public Finance</name></policyArea>
<actions>
<item><actionDate>2025-07-04</actionDate><text>Became Public Law No: 119-21.</text><type>President</type><actionCode>36000</actionCode><sourceSystem><name>Library of Congress</name></sourceSystem></item>
<item><actionDate>2025-05-22</actionDate><text>Passed/agreed to in House: On passage Passed by recorded vote: 215 - 214.</text><type>Floor</type><actionCode>8000</actionCode><sourceSystem><name>Library of Congress</name></sourceSystem></item>
<item><actionDate>2025-05-22</actionDate><text>On passage Passed by recorded vote: 215 - 214 (Roll no. 145).</text><type>Floor</type><actionCode>H37300</actionCode><sourceSystem><name>House floor actions</name></sourceSystem></item>
<item><actionDate>2025-07-01</actionDate><text>Passed Senate with an amendment by Yea-Nay Vote. 51 - 50.</text><actionCode>17000</actionCode></item>
</actions>
<laws><item><type>Public Law</type><number>119-21</number></item></laws>
<summaries><summary><versionCode>00</versionCode><actionDate>2025-05-20</actionDate><actionDesc>Introduced in House</actionDesc>
<text>&lt;p&gt;&lt;strong&gt;One Big Beautiful Bill Act&lt;/strong&gt;&lt;/p&gt;&lt;p&gt;This bill reduces taxes &amp;amp; more.&lt;/p&gt;</text></summary></summaries>
<latestAction><actionDate>2025-07-04</actionDate><text>Became Public Law No: 119-21.</text></latestAction>
<constitutionalAuthorityStatementText><![CDATA[<pre>[Congressional Record Volume 171, Number 54 (Tuesday, March 25, 2025)][House]From the Congressional Record Online through the Government Publishing Office [<a href="https://www.gpo.gov">www.gpo.gov</a>]By Mr. SMUCKER:H.R. 1.Congress has the power to enact this legislation.The single subject of this legislation is taxes.[Page H1275]</pre>]]></constitutionalAuthorityStatementText>
<committeeReports><committeeReport><citation>H. Rept. 119-106</citation></committeeReport><committeeReport><citation>H. Rept. 119-106</citation></committeeReport></committeeReports>
<cboCostEstimates><item><pubDate>2025-05-20T10:00:00Z</pubDate><title>H.R. 1</title><url>https://www.cbo.gov/publication/61000</url><description>As reported</description></item></cboCostEstimates>
<textVersions>
<item><type>Enrolled Bill</type><date /><formats><item><url>https://www.govinfo.gov/content/pkg/BILLS-119hr1enr/uslm/BILLS-119hr1enr.xml</url></item><item><url>https://www.govinfo.gov/content/pkg/BILLS-119hr1enr/xml/BILLS-119hr1enr.xml</url></item></formats></item>
<item><type>Introduced in House</type><date>2025-05-20T04:00:00Z</date><formats><item><url>https://www.govinfo.gov/content/pkg/BILLS-119hr1ih/xml/BILLS-119hr1ih.xml</url></item></formats></item>
</textVersions>
<amendments><amendment><number>7030</number><congress>119</congress><type>SAMDT</type><updateDate>2026-11-19T21:03:08Z</updateDate>
<sponsors><item><bioguideId>B1</bioguideId><fullName>Sen. B</fullName></item></sponsors>
<cosponsors><item><bioguideId>C1</bioguideId><isOriginalCosponsor>True</isOriginalCosponsor><sponsorshipDate>2026-11-19</sponsorshipDate></item></cosponsors>
<submittedDate>2026-11-19T05:00:00Z</submittedDate><chamber>Senate</chamber>
<amendedBill><congress>119</congress><type>HR</type><number>1</number></amendedBill>
<amendedAmendment><number>6883</number><congress>119</congress><type>SAMDT</type></amendedAmendment>
<purpose>To strike section 2.</purpose>
<actions><count>2</count><actions>
<item><actionDate>2026-11-19</actionDate><type>IntroReferral</type><actionCode>Intro-S</actionCode><sourceSystem><name>Library of Congress</name></sourceSystem></item>
<item><actionDate>2026-11-20</actionDate><sourceSystem><name>Senate</name></sourceSystem><text>Amendment SA 7030 not agreed to in Senate by Yea-Nay Vote. 40 - 58. Record Vote Number: 268.</text><type>Floor</type>
<recordedVotes><recordedVote><rollNumber>268</rollNumber><chamber>Senate</chamber><congress>119</congress><sessionNumber>2</sessionNumber></recordedVote></recordedVotes></item>
</actions></actions>
<latestAction><actionDate>2026-11-20</actionDate><text>Amendment SA 7030 not agreed to in Senate.</text></latestAction>
</amendment></amendments>
</bill></billStatus>"""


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
    members.save_members(conn, json.dumps(people))
    return conn


class Case(unittest.TestCase):
    def seeded(self):
        conn = seeded()
        self.addCleanup(conn.close)
        return conn


class VoteParseTests(Case):
    def test_house_roll_call_is_normalized(self):
        roll, ballots = votes.parse_house(HOUSE, "u")
        self.assertEqual(
            (roll["id"], roll["vote_date"], roll["vote_time"], roll["bill_id"], roll["category"]),
            ("h119-2-93", "2026-03-18", "17:21", "hr556-119", "passage"),
        )
        self.assertEqual([b["position"] for b in ballots], ["yea", "not_voting", "yea", "nay", "nay"])

    def test_senate_nomination_maps_lis_ids_and_reports_unknown(self):
        conn = self.seeded()
        roll, ballots = votes.parse_senate(SENATE, "u")
        self.assertEqual(
            (roll["id"], roll["vote_date"], roll["vote_time"], roll["nomination"], roll["bill_id"], roll["category"]),
            ("s119-2-282", "2026-12-01", "17:00", "PN1272-7", None, "nomination"),
        )
        saved, unknown = votes.save(conn, roll, ballots)
        self.assertEqual((saved, unknown), (1, ["S999"]))
        self.assertEqual(conn.execute("SELECT bioguide_id, position FROM votes").fetchone()[:], ("S1", "nay"))

    def test_bill_ids_from_vote_records(self):
        cases = {
            "H R 556": "hr556-119",
            "H RES 122": "hres122-119",
            "S.J.Res. 221": "sjres221-119",
            "H CON RES 7": "hconres7-119",
            "S. 12": "s12-119",
            "QUORUM": None,
            "PN1272-7": None,
            "": None,
        }
        for raw, want in cases.items():
            self.assertEqual(votes.bill_id(raw, 119), want, raw)

    def test_categories(self):
        cases = {
            ("On Motion to Suspend the Rules and Pass", ""): "passage",
            ("On Agreeing to the Resolution", "Providing for consideration of H.R. 9"): "procedural",
            ("On Agreeing to the Amendment", ""): "amendment",
            ("On Passage", "Clean Water Amendments Act"): "passage",
            ("On Motion to Concur in the Senate Amendment", ""): "passage",
            ("On Ordering the Previous Question", ""): "procedural",
            ("On the Cloture Motion", ""): "cloture",
            ("Election of the Speaker", ""): "election",
            ("Call of the House", "QUORUM"): "other",
            ("On Overriding the Veto", ""): "veto_override",
            ("On the Motion to Proceed", ""): "procedural",
        }
        for (q, d), want in cases.items():
            self.assertEqual(votes.category(q, d), want, q)

    def test_congress_year_math(self):
        self.assertEqual(
            (
                votes.congress_for_year(2025),
                votes.congress_for_year(2026),
                votes.session_for_year(2026),
                votes.year_for(119, 1),
                votes.year_for(119, 2),
            ),
            (119, 119, 2, 2025, 2026),
        )


class StatsTests(Case):
    def test_missed_and_with_party(self):
        conn = self.seeded()
        votes.save(conn, *votes.parse_house(HOUSE, "u"))
        stats = {
            r["bioguide_id"]: (r["missed_pct"], r["with_party_pct"])
            for r in conn.execute("SELECT * FROM member_vote_stats")
        }
        self.assertEqual(stats["B1"], (100.0, None))
        self.assertEqual(stats["A1"], (0.0, 100.0))
        self.assertEqual(stats["C1"], (0.0, 0.0))
        self.assertEqual(stats["D1"], (0.0, 100.0))

    def test_bill_stats_count_law_and_bipartisan(self):
        conn = self.seeded()
        bills.save(conn, bills.parse_bill(BILL), "2026-01-01T00:00", "now")
        row = conn.execute("SELECT * FROM member_bill_stats WHERE bioguide_id='A1'").fetchone()
        self.assertEqual(
            (row["sponsored"], row["became_law"], row["bipartisan"], row["bipartisan_pct"]), (1, 1, 1, 100.0)
        )
        card = conn.execute("SELECT * FROM member_scorecard WHERE bioguide_id='A1'").fetchone()
        self.assertTrue(card["photo_url"].endswith("/A1.jpg"))

    def test_daily_activity_lists_passage_and_law(self):
        conn = self.seeded()
        votes.save(conn, *votes.parse_house(HOUSE, "u"))
        bills.save(conn, bills.parse_bill(BILL), "2026-01-01T00:00", "now")
        what = {(r["day"], r["what"]) for r in conn.execute("SELECT * FROM daily_activity")}
        self.assertTrue(
            {
                ("2026-03-18", "passage"),
                ("2025-07-04", "became_law"),
                ("2025-05-22", "passed_house"),
                ("2025-07-01", "passed_senate"),
            }
            <= what
        )


class BillTests(Case):
    def test_billstatus_parse(self):
        row, actions, summaries, cosponsors, links = bills.parse_bill(BILL)
        self.assertEqual(
            row["authority_statement"],
            "By Mr. SMUCKER:H.R. 1.Congress has the power to enact this legislation.The single subject of this legislation is taxes.",
        )
        self.assertEqual(links["reports"], ["H. Rept. 119-106"])
        self.assertEqual(links["estimates"][0]["url"], "https://www.cbo.gov/publication/61000")
        self.assertEqual(
            [(v["version"], v["version_date"], v["url"].rsplit("/", 1)[1]) for v in links["texts"]],
            [("enr", None, "BILLS-119hr1enr.xml"), ("ih", "2025-05-20T04:00:00Z", "BILLS-119hr1ih.xml")],
        )
        self.assertEqual(
            (
                row["id"],
                row["short_title"],
                row["sponsor_id"],
                row["passed_house_date"],
                row["passed_senate_date"],
                row["became_law_date"],
                row["law_number"],
            ),
            ("hr1-119", "One Big Beautiful Bill Act", "A1", "2025-05-22", "2025-07-01", "2025-07-04", "119-21"),
        )
        self.assertEqual(row["url"], "https://www.congress.gov/bill/119th-congress/house-bill/1")
        self.assertEqual([a["action_date"] for a in actions], sorted(a["action_date"] for a in actions))
        self.assertEqual(summaries[0]["text"], "One Big Beautiful Bill Act\n\nThis bill reduces taxes & more.")
        self.assertEqual(
            [(c["bioguide_id"], c["is_original"], c["withdrawn_date"]) for c in cosponsors],
            [("C1", 1, None), ("B1", 0, "2025-06-01")],
        )

    def test_amendments_keep_sponsor_target_and_roll_call(self):
        conn = self.seeded()
        for _ in range(2):
            bills.save(conn, bills.parse_bill(BILL), "m", "now")
        row = conn.execute("SELECT * FROM bill_amendments").fetchone()
        self.assertEqual(
            (
                row["id"],
                row["bill_id"],
                row["amends_amendment_id"],
                row["sponsor_id"],
                row["chamber"],
                row["submitted_date"],
            ),
            ("samdt7030-119", "hr1-119", "samdt6883-119", "B1", "senate", "2026-11-19"),
        )
        actions = conn.execute("SELECT roll_call_id FROM bill_amendment_actions ORDER BY seq").fetchall()
        self.assertEqual([a[0] for a in actions], [None, "s119-2-268"])
        self.assertEqual(conn.execute("SELECT bioguide_id FROM bill_amendment_cosponsors").fetchall()[0][0], "C1")

    def test_saving_twice_replaces_children(self):
        conn = self.seeded()
        for _ in range(2):
            bills.save(conn, bills.parse_bill(BILL), "m", "now")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM bill_actions").fetchone()[0], 4)

    def test_govinfo_listing(self):
        text = json.dumps(
            {
                "files": [
                    {
                        "name": "BILLSTATUS-119hr152.xml",
                        "link": "https://x/BILLSTATUS-119hr152.xml",
                        "formattedLastModifiedTime": "13-Jul-2026 23:36",
                        "folder": False,
                    },
                    {"name": "readme.txt", "link": "x", "formattedLastModifiedTime": "1-Jan-2026 00:00"},
                ]
            }
        )
        self.assertEqual(
            bills.parse_listing(text),
            [{"path": "https://x/BILLSTATUS-119hr152.xml", "bill_id": "hr152-119", "modified": "2026-07-13T23:36:00Z"}],
        )

    def test_congress_api_list(self):
        text = json.dumps(
            {
                "bills": [
                    {
                        "congress": 119,
                        "type": "S",
                        "number": "4010",
                        "title": "T",
                        "latestAction": {"actionDate": "2026-03-05", "text": "Read twice"},
                        "updateDate": "2026-12-08",
                    }
                ],
                "pagination": {"count": 1},
            }
        )
        rows, more = congress_api.parse_bill_list(text)
        self.assertFalse(more)
        self.assertEqual(
            (rows[0]["bill_id"], rows[0]["path"]),
            ("s4010-119", "https://www.govinfo.gov/bulkdata/BILLSTATUS/119/s/BILLSTATUS-119s4010.xml"),
        )


class MemberTests(Case):
    def test_members_terms_and_party_codes(self):
        conn = self.seeded()
        row = conn.execute("SELECT * FROM members WHERE bioguide_id='S1'").fetchone()
        self.assertEqual((row["party"], row["chamber"], row["lis_id"], row["in_office"]), ("D", "senate", "S428", 1))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM terms WHERE bioguide_id='A1'").fetchone()[0], 2)

    def test_profile_has_contact_details_service_and_next_election(self):
        conn = self.seeded()
        sue = person("S1", "Sue", "Sen", "Democrat", kind="sen", end="2031-01-03", lis="S428", state="MD")
        sue["terms"][0]["type"] = "rep"
        sue["terms"][-1] |= {
            "class": 1,
            "state_rank": "junior",
            "url": "https://www.sen.senate.gov",
            "contact_form": "https://www.sen.senate.gov/contact",
            "phone": "202-224-0000",
            "address": "1 Russell Senate Office Building Washington DC 20510",
        }
        members.save_members(conn, json.dumps([sue]))
        row = conn.execute("SELECT * FROM member_profile WHERE bioguide_id='S1'").fetchone()
        self.assertEqual(
            (row["website"], row["phone"], row["senate_class"], row["state_rank"]),
            ("https://www.sen.senate.gov", "202-224-0000", 1, "junior"),
        )
        self.assertEqual((row["term_end"], row["seat_election_year"]), ("2031-01-03", 2030))
        self.assertEqual((row["first_took_office"], row["in_chamber_since"]), ("2019-01-03", "2025-01-03"))

    def test_appointed_seat_is_up_at_the_special_election_that_ends_it(self):
        conn = self.seeded()
        husted = person("H1", "Jon", "Husted", "Republican", kind="sen", end="2026-12-15", state="OH")
        husted["terms"][-1]["how"] = "appointment"
        members.save_members(conn, json.dumps([husted]))
        row = conn.execute("SELECT * FROM member_profile WHERE bioguide_id='H1'").fetchone()
        self.assertEqual((row["took_seat_by"], row["seat_election_year"]), ("appointment", 2026))

    def test_links_to_other_sites_and_social_accounts(self):
        conn = self.seeded()
        ann = person("A1", "Ann", "Able", "Republican")
        ann["id"] |= {"fec": ["H0UT01000", "S2UT00000"], "wikipedia": "Ann Able", "govtrack": 400001}
        social = [
            {"id": {"bioguide": "A1"}, "social": {"twitter": "RepAble", "bluesky": "able.bsky.social"}},
            {"id": {"bioguide": "ZZ"}, "social": {"twitter": "Nobody"}},
        ]
        self.assertEqual(members.save_links(conn, json.dumps([ann]), json.dumps(social)), 6)
        members.save_links(conn, json.dumps([ann]), json.dumps(social[:1]))
        rows = conn.execute(
            "SELECT kind, value FROM member_links WHERE bioguide_id='A1' ORDER BY kind, value"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in rows],
            [
                ("bluesky", "able.bsky.social"),
                ("fec", "H0UT01000"),
                ("fec", "S2UT00000"),
                ("govtrack", "400001"),
                ("twitter", "RepAble"),
                ("wikipedia", "Ann Able"),
            ],
        )

    def test_people_who_left_before_this_congress_are_skipped(self):
        old = person("Z1", "Old", "Timer", "Republican", end="2023-01-03")
        old["terms"] = old["terms"][:1]
        self.assertEqual(members.member_rows([old], False), ([], []))

    def test_dropping_out_of_current_marks_not_in_office(self):
        conn = self.seeded()
        members.save_members(conn, json.dumps([person("A1", "Ann", "Able", "Republican")]))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM members WHERE in_office=1").fetchone()[0], 1)

    def test_committees_and_subcommittees(self):
        conn = self.seeded()
        committees = [
            {
                "thomas_id": "HSAG",
                "name": "Agriculture",
                "type": "house",
                "subcommittees": [{"thomas_id": "15", "name": "Forestry"}],
            }
        ]
        membership = {
            "HSAG15": [{"bioguide": "A1", "party": "majority", "rank": 1, "title": "Chairman"}],
            "XXXX": [{"bioguide": "A1"}],
        }
        self.assertEqual(members.save_committees(conn, json.dumps(committees), json.dumps(membership)), (2, 1))
        self.assertEqual(conn.execute("SELECT parent_id FROM committees WHERE id='HSAG15'").fetchone()[0], "HSAG")


PDFS = Path(__file__).resolve().parents[2] / "packages" / "house-disclosures" / "tests" / "fixtures" / "pdfs"


def trade(**kw):
    row = {
        "owner": None,
        "asset": "Acme Corp (ACME)",
        "asset_type": "ST",
        "ticker": "ACME",
        "transaction_type": "purchase",
        "trade_date": "2026-03-02",
        "notified_date": "2026-03-10",
        "amount_min": 1001,
        "amount_max": 15000,
    }
    return {**row, **kw}


class TradeTests(Case):
    def test_a_report_becomes_rows_with_our_codes(self):
        filing = Filing(
            kind="ptr",
            expected_rows=3,
            trades=[
                Trade(
                    "spouse", "Acme Corp (ACME)", "ST", "ACME", "sale", "2026-03-02", "2026-03-10", 1001, 15000, "", 1
                ),
                Trade(
                    "self", "Litecoin (LTC)", "CT", "LTC", "purchase", "2026-03-02", None, 1001, 15000, "", 1, "Amended"
                ),
            ],
        )
        rows, problem = trades.from_filing(filing)
        self.assertEqual(
            [(r["owner"], r["ticker"], r["change"]) for r in rows], [("SP", "ACME", None), (None, None, "Amended")]
        )
        self.assertEqual(problem, "read 2 of 3 rows")
        with self.assertRaises(ValueError):
            trades.from_filing(Filing(kind="annual"))

    def test_impossible_dates_are_left_blank_and_noted(self):
        conn = self.seeded()
        conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, filing_date, source_url) VALUES ('1', 2026, '2026-03-31', 'u')"
        )
        rows = [
            trade(),
            trade(trade_date="2026-04-02"),
            trade(trade_date="2016-03-02"),
            trade(notified_date="2026-03-01"),
            trade(notified_date="2026-04-01"),
        ]
        trades.save_trades(conn, "1", rows)
        got = [tuple(r) for r in conn.execute("SELECT trade_date, notified_date FROM stock_trades ORDER BY seq")]
        ok, told = "2026-03-02", "2026-03-10"
        self.assertEqual(got, [(ok, told), (None, told), (None, told), (ok, None), (ok, None)])
        self.assertEqual(conn.execute("SELECT error FROM ptr_filings").fetchone()[0], "4 impossible dates left blank")

    def listed(self, conn, filing_id, year=2026, status="listed"):
        conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, filing_date, status, source_url) VALUES (?, ?, '2026-12-01', ?, 'u')",
            (filing_id, year, status),
        )

    def test_reports_are_read_once_and_again_from_disk_when_the_parser_changes(self):
        conn, asked = self.seeded(), []
        self.listed(conn, "20034528")
        self.listed(conn, "8220747")

        def get(conn, source, url, **k):
            if url.endswith("FD.zip"):
                return None
            asked.append(url)
            return (PDFS / f"{'20034528' if len(asked) == 1 else '8220747'}.pdf").read_bytes()

        self.addCleanup(setattr, sync, "fetch", sync.fetch)
        self.addCleanup(setattr, trades, "PARSER", trades.PARSER)
        sync.fetch = get
        counts = lambda: {k: v for k, v in sync.sync_trades(conn, (2026,), time.time() + 60).items() if v}
        self.assertEqual(counts(), {"parsed": 1, "paper": 1})
        self.assertEqual(counts(), {})
        first = [tuple(r) for r in conn.execute("SELECT * FROM stock_trades")]
        conn.execute("UPDATE stock_trades SET asset = 'garbled'")
        trades.PARSER += 1
        self.assertEqual(counts(), {"parsed": 1})
        self.assertEqual([tuple(r) for r in conn.execute("SELECT * FROM stock_trades")], first)
        self.assertEqual(len(asked), 2)

    def test_index_keeps_ptrs_and_matches_members(self):
        import io
        import zipfile

        xml = (
            "<FinancialDisclosure><Member><Last>Able</Last><First>Ann</First><FilingType>P</FilingType>"
            "<StateDst>UT01</StateDst><FilingDate>3/31/2026</FilingDate><DocID>20034201</DocID></Member>"
            "<Member><Last>Able</Last><First>Ann</First><FilingType>A</FilingType><StateDst>UT01</StateDst>"
            "<FilingDate>3/31/2026</FilingDate><DocID>1</DocID></Member>"
            "<Member><Last>Cole</Last><First>Cy</First><FilingType>P</FilingType><StateDst>UT01</StateDst>"
            "<FilingDate>1/2/2026</FilingDate><DocID>8221</DocID></Member></FinancialDisclosure>"
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("2026FD.xml", xml)
        filings = trades.parse_index(buf.getvalue(), 2026)
        self.assertEqual(
            [(f["filing_id"], f["filing_date"], f["electronic"]) for f in filings],
            [("20034201", "2026-03-31", True), ("8221", "2026-01-02", False)],
        )
        conn = self.seeded()
        for f in filings:
            trades.save_filing(conn, f)
        rows = [
            trade(trade_date="2026-01-02"),
            trade(transaction_type="sale_partial"),
            trade(notified_date="2026-03-03"),
        ]
        trades.save_trades(conn, "20034201", rows)
        rows = conn.execute("SELECT filing_id, bioguide_id, status, trades FROM ptr_filings ORDER BY 1").fetchall()
        self.assertEqual([tuple(r) for r in rows], [("20034201", "A1", "parsed", 3), ("8221", "C1", "paper", None)])
        stats = conn.execute("SELECT * FROM member_trade_stats").fetchone()
        self.assertEqual((stats["trades"], stats["purchases"], stats["sales"], stats["reported_late"]), (3, 2, 1, 1))


class LockTests(Case):
    def test_second_copy_of_a_job_is_skipped(self):
        import fcntl

        conn = self.seeded()
        held = open(run.DATA / "votes.lock", "w")
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ran = []
        self.assertEqual(run.job(conn, "votes", lambda: ran.append(1)), 0)
        self.assertEqual(ran, [])
        held.close()
        run.job(conn, "votes", lambda: ran.append(1))
        self.assertEqual(ran, [1])


class FallbackTests(Case):
    def setUp(self):
        self.calls = []
        self.real_fetch = sync.fetch

    def tearDown(self):
        sync.fetch = self.real_fetch
        os.environ.pop("CONGRESS_API_KEY", None)

    def fake(self, api_fails):
        def fetch(conn, source, url, body=None, delay=None, missing_ok=False, headers=None):
            self.calls.append(source)
            if source == "api.congress.gov":
                if api_fails:
                    raise IOError("api.congress.gov: HTTP 503")
                return json.dumps(
                    {
                        "bills": [
                            {
                                "congress": 119,
                                "type": "HR",
                                "number": "1",
                                "updateDate": "2026-12-08",
                                "latestAction": {"actionDate": "2026-12-08", "text": "x"},
                            }
                        ],
                        "pagination": {},
                    }
                )
            if "bulkdata/json" in url:
                return json.dumps(
                    {
                        "files": [
                            {
                                "name": "BILLSTATUS-119hr1.xml",
                                "link": "https://g/BILLSTATUS-119hr1.xml",
                                "formattedLastModifiedTime": "08-Dec-2026 10:00",
                            }
                        ]
                    }
                )
            return BILL

        sync.fetch = fetch

    def test_api_failure_falls_back_to_govinfo_listing(self):
        os.environ["CONGRESS_API_KEY"] = "k"
        self.fake(api_fails=True)
        conn = self.seeded()
        conn.execute("INSERT INTO bill_files VALUES ('p', 'hr9-119', '2026-01-01', '2026-01-01')")
        result = run.bills_job(conn, time.time() + 30, 10, today=date(2026, 12, 9))
        self.assertIn("fell back", result["note"])
        self.assertEqual(result["fetched"], 1)
        self.assertEqual(conn.execute("SELECT short_title FROM bills").fetchone()[0], "One Big Beautiful Bill Act")

    def test_api_success_skips_listing_once_backfilled(self):
        os.environ["CONGRESS_API_KEY"] = "k"
        self.fake(api_fails=False)
        conn = self.seeded()
        conn.execute("INSERT INTO bill_files VALUES ('p', 'hr9-119', '2026-01-01', '2026-01-01')")
        result = run.bills_job(conn, time.time() + 30, 10, today=date(2026, 12, 9))
        self.assertEqual(result["note"], "api ok")
        self.assertNotIn("govinfo_queued", result)
        self.assertEqual(result["fetched"], 1)


class HousekeepingTests(Case):
    def test_paused_source_is_not_requested(self):
        conn = self.seeded()
        conn.execute(
            "INSERT INTO source_state (source, paused_until, failures) VALUES ('senate.gov', '2999-01-01T00:00:00Z', 1)"
        )
        real = fetch.scraper.request
        fetch.scraper.request = lambda *a, **k: self.fail("requested a paused source")
        self.addCleanup(setattr, fetch.scraper, "request", real)
        with self.assertRaises(fetch.Blocked):
            fetch.fetch(conn, "senate.gov", "https://www.senate.gov/x", delay=(0, 0))

    def test_runs_left_running_are_marked_interrupted(self):
        conn = self.seeded()
        conn.execute("INSERT INTO crawl_runs (job, started_at) VALUES ('votes', '2026-12-09T05:00:00Z')")
        conn.execute("INSERT INTO crawl_runs (job, started_at) VALUES ('bills', '2026-12-09T05:00:00Z')")
        run.job(conn, "votes", lambda: "ok")
        rows = [tuple(r) for r in conn.execute("SELECT job, status FROM crawl_runs ORDER BY id")]
        self.assertEqual(rows, [("votes", "interrupted"), ("bills", "running"), ("votes", "complete")])

    def test_one_timestamp_format(self):
        self.assertEqual(
            [
                db.utc_stamp(v)
                for v in (
                    "2026-12-08",
                    "2026-12-08T10:05",
                    "2026-12-08T10:05:07Z",
                    "2026-12-08T05:05:07-05:00",
                    "",
                    None,
                )
            ],
            [
                "2026-12-08T23:59:59Z",
                "2026-12-08T10:05:00Z",
                "2026-12-08T10:05:07Z",
                "2026-12-08T10:05:07Z",
                None,
                None,
            ],
        )

    def test_same_day_api_update_requeues_a_fetched_bill(self):
        conn = self.seeded()
        sync.queue(conn, "p", "hr1-119", "2026-12-08T09:00")
        conn.execute("UPDATE bill_files SET fetched_modified='2026-12-08T10:00:00Z'")
        self.assertEqual(sync.queue(conn, "p", "hr1-119", "2026-12-08"), 1)
        due = conn.execute("SELECT COUNT(*) FROM bill_files WHERE listed_modified > fetched_modified").fetchone()[0]
        self.assertEqual(due, 1)

    def test_schema_setup_runs_twice_and_keeps_added_columns(self):
        conn = connect(":memory:")
        self.addCleanup(conn.close)
        db.prepare(conn.pg)
        cols = {
            r[0]
            for r in conn.execute(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_name = 'ptr_filings' AND table_schema = current_schema()"
            )
        }
        self.assertTrue({"chamber", "error", "read_by"} <= cols)

    def test_congress_ordinals_and_start(self):
        self.assertEqual(
            [bills.ordinal(n) for n in (119, 120, 121, 122, 123, 111, 112, 113)],
            ["119th", "120th", "121st", "122nd", "123rd", "111th", "112th", "113th"],
        )
        self.assertEqual(
            (members.congress_start(date(2026, 12, 9)), members.congress_start(date(2027, 2, 1))),
            ("2025-01-03", "2027-01-03"),
        )

    def test_api_key_comes_from_env_or_collector_env_file(self):
        env = Path(tempfile.mkdtemp()) / ".env"
        self.assertIsNone(congress_api.api_key(env))
        env.write_text("# comment\nCONGRESS_API_KEY= abc \n")
        self.assertEqual(congress_api.api_key(env), "abc")
        os.environ["CONGRESS_API_KEY"] = "from-env"
        self.addCleanup(os.environ.pop, "CONGRESS_API_KEY", None)
        self.assertEqual(congress_api.api_key(env), "from-env")

    def test_unreadable_ptr_records_the_error(self):
        conn = self.seeded()
        conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, status, source_url) VALUES ('2001', 2026, 'listed', 'u')"
        )
        real = sync.fetch
        sync.fetch = lambda conn, source, url, **k: None if url.endswith("FD.zip") else b"%PDF-1.7 not really"
        self.addCleanup(setattr, sync, "fetch", real)
        result = sync.sync_trades(conn, (2026,), time.time() + 30)
        self.assertEqual(result["failed"], 1)
        status, error = conn.execute("SELECT status, error FROM ptr_filings").fetchone()
        self.assertEqual(status, "failed")
        self.assertRegex(error, r"^\w+(Error|Exception)\b.*: ")


class SenateSyncTests(Case):
    def setUp(self):
        self.real_fetch, self.real_archive = sync.fetch, sync.archive
        self.urls = []
        sync.archive = lambda *a: None

    def tearDown(self):
        sync.fetch, sync.archive = self.real_fetch, self.real_archive

    def fake(self, numbers):
        menu = (
            "<vote_summary><votes>"
            + "".join(f"<vote><vote_number>{n:05d}</vote_number></vote>" for n in numbers)
            + "</votes></vote_summary>"
        )

        def fetch(conn, source, url, body=None, delay=None, missing_ok=False, headers=None):
            self.urls.append(url)
            if "vote_menu" in url:
                return menu
            _, session, number = url.rsplit("/", 1)[1][: -len(".xml")].split("_")[1:]
            return SENATE.replace(
                "<vote_number>282</vote_number>", f"<vote_number>{int(number)}</vote_number>"
            ).replace("<session>2</session>", f"<session>{session}</session>")

        sync.fetch = fetch

    def test_fetches_only_missing_votes_oldest_first_up_to_the_cap(self):
        self.fake([5, 1, 2, 3, 4])
        conn = self.seeded()
        conn.execute(
            "INSERT INTO roll_calls (id, chamber, congress, session, number, vote_date, category, source_url) "
            "VALUES ('s119-2-1', 'senate', 119, 2, 1, '2026-01-05', 'other', 'u')"
        )
        added, unknown = sync.sync_senate(conn, 119, 2, time.time() + 30, limit=2)
        self.assertEqual(added, 2)
        self.assertEqual(unknown, ["S999"])
        self.assertEqual([u.rsplit("_", 1)[1] for u in self.urls[1:]], ["00002.xml", "00003.xml"])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM roll_calls WHERE chamber='senate'").fetchone()[0], 3)

    def test_cap_is_shared_across_sessions(self):
        self.fake([1, 2, 3])
        real_house = sync.sync_house
        sync.sync_house = lambda *a: 0
        try:
            result = sync.sync_votes(self.seeded(), time.time() + 30, today=date(2026, 12, 9), senate_max=4)
        finally:
            sync.sync_house = real_house
        self.assertEqual(result["senate"], 4)
        self.assertEqual(sum("vote_menu" in u for u in self.urls), 2)

    def test_block_records_what_the_site_said(self):
        real = fetch.scraper.request
        fetch.scraper.request = lambda *a, **k: (403, b"<html><h1>Access Denied</h1> Reference #18.abc</html>")
        self.addCleanup(setattr, fetch.scraper, "request", real)
        conn = self.seeded()
        with self.assertRaises(fetch.Blocked):
            fetch.fetch(conn, "senate.gov", "https://www.senate.gov/x.xml", delay=(0, 0))
        row = conn.execute("SELECT paused_until, last_error FROM source_state WHERE source='senate.gov'").fetchone()
        self.assertIsNotNone(row["paused_until"])
        self.assertIn("Access Denied Reference #18.abc", row["last_error"])


class ImportArchivedTests(Case):
    def test_archived_xml_loads_without_fetching(self):
        import gzip

        conn = self.seeded()
        with tempfile.TemporaryDirectory() as tmp:
            day = Path(tmp) / "senate.gov" / "2026-12-09"
            day.mkdir(parents=True)
            for name, xml in (("119_2_282_120000", SENATE), ("2026_roll93_120000", HOUSE), ("junk", "<html/>")):
                with gzip.open(day / f"{name}.gz", "wt", encoding="utf-8") as f:
                    f.write(xml)
            result = sync.import_archived(conn, tmp)
        self.assertEqual((result["senate"], result["house"], result["skipped"]), (1, 1, 1))
        self.assertEqual(result["unknown_senators"], ["S999"])
        url = conn.execute("SELECT source_url FROM roll_calls WHERE id='s119-2-282'").fetchone()[0]
        self.assertEqual(url, "https://www.senate.gov/legislative/LIS/roll_call_votes/vote1192/vote_119_2_00282.xml")
        self.assertEqual(
            conn.execute("SELECT source_url FROM roll_calls WHERE id='h119-2-93'").fetchone()[0],
            "https://clerk.house.gov/evs/2026/roll093.xml",
        )


if __name__ == "__main__":
    unittest.main()
