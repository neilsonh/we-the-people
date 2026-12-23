import json
import os
import tempfile
import unittest
from datetime import date

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from core.db import connect
from federal.rules import endpoints as ep
from federal.rules import jobs, register

AGENCIES = json.dumps(
    [
        {
            "agency_url": "https://www.hhs.gov",
            "child_ids": [45],
            "description": "The Department of Health and Human Services protects health.",
            "id": 221,
            "logo": None,
            "name": "Health and Human Services Department",
            "parent_id": None,
            "short_name": "HHS",
            "slug": "health-and-human-services-department",
            "url": "https://www.federalregister.gov/agencies/health-and-human-services-department",
        },
        {
            "agency_url": "",
            "description": None,
            "id": 45,
            "name": "Centers for Medicare & Medicaid Services",
            "parent_id": 221,
            "short_name": "CMS",
            "slug": "centers-for-medicare-medicaid-services",
            "url": "https://www.federalregister.gov/agencies/centers-for-medicare-medicaid-services",
        },
    ]
)
PROPOSED = {
    "document_number": "2025-01111",
    "type": "Proposed Rule",
    "subtype": None,
    "title": "Medicare Program; Payment Policies",
    "abstract": "This proposed rule would revise payment policies.",
    "action": "Proposed rule.",
    "publication_date": "2025-01-15",
    "signing_date": None,
    "comments_close_on": "2025-03-17",
    "effective_on": None,
    "dates": "Comments must be received by March 17, 2025.",
    "significant": None,
    "page_length": 12,
    "start_page": 4001,
    "end_page": 4012,
    "volume": 90,
    "citation": "90 FR 4001",
    "docket_ids": ["CMS-1234-P"],
    "regulation_id_numbers": ["0938-AV00"],
    "regulation_id_number_info": {
        "0938-AV00": {
            "issue": "202410",
            "html_url": "https://www.federalregister.gov/regulations/0938-AV00/payment-policies",
            "title": "Payment Policies",
            "priority_category": "Section 3(f)(1) Significant",
        }
    },
    "cfr_references": [{"chapter": None, "citation_url": None, "part": "410", "title": 42}],
    "topics": ["Health facilities", "Medicare"],
    "executive_order_number": None,
    "presidential_document_number": None,
    "proclamation_number": None,
    "president": {"identifier": "joe-biden", "name": "Joseph R. Biden Jr."},
    "html_url": "https://www.federalregister.gov/documents/2025/01/15/2025-01111/payment-policies",
    "pdf_url": "https://www.govinfo.gov/content/pkg/FR-2025-01-15/pdf/2025-01111.pdf",
    "raw_text_url": "https://www.federalregister.gov/documents/full_text/text/2025/01/15/2025-01111.txt",
    "full_text_xml_url": "https://www.federalregister.gov/documents/full_text/xml/2025/01/15/2025-01111.xml",
    "comment_url": "http://www.regulations.gov/commenton/CMS-2025-0001-0001",
    "regulations_dot_gov_url": "http://www.regulations.gov/commenton/CMS-2025-0001-0001",
    "correction_of": None,
    "agencies": [
        {
            "raw_name": "DEPARTMENT OF HEALTH AND HUMAN SERVICES",
            "name": "Health and Human Services Department",
            "id": 221,
        },
        {
            "raw_name": "Centers for Medicare & Medicaid Services",
            "name": "Centers for Medicare & Medicaid Services",
            "id": 45,
        },
        {"raw_name": "Office of the Secretary"},
    ],
}
FINAL = PROPOSED | {
    "document_number": "2025-09999",
    "type": "Rule",
    "action": "Final rule.",
    "publication_date": "2025-02-03",
    "comments_close_on": None,
    "effective_on": "2025-04-01",
    "significant": True,
    "comment_url": None,
    "regulations_dot_gov_url": None,
}
ORDER = {
    "document_number": "2025-02222",
    "type": "Presidential Document",
    "subtype": "Executive Order",
    "title": "Reviewing Federal Payments",
    "publication_date": "2025-02-10",
    "signing_date": "2025-02-05",
    "executive_order_number": "14200",
    "presidential_document_number": "14200",
    "president": {"identifier": "donald-trump", "name": "Donald Trump"},
    "agencies": [
        {"raw_name": "EXECUTIVE OFFICE OF THE PRESIDENT", "name": "Executive Office of the President", "id": 538}
    ],
}
CORRECTION = FINAL | {
    "document_number": "C1-2025-09999",
    "publication_date": "2025-02-12",
    "correction_of": "https://www.federalregister.gov/api/v1/documents/2025-09999",
    "regulation_id_numbers": [],
    "regulation_id_number_info": {},
}


def page(*documents, count=None, pages=1):
    return json.dumps(
        {"count": len(documents) if count is None else count, "total_pages": pages, "results": list(documents)}
    )


class Register:
    def __init__(self, documents, per_page=1000):
        self.documents, self.per_page, self.asked = list(documents), per_page, []

    def __call__(self, conn, source, url, **kwargs):
        if url == ep.AGENCIES:
            return AGENCIES
        query = dict(part.split("=", 1) for part in url.split("?", 1)[1].split("&") if "%5B%5D" not in part)
        start = query["conditions%5Bpublication_date%5D%5Bgte%5D"]
        end = query["conditions%5Bpublication_date%5D%5Blte%5D"]
        number = int(query["page"])
        self.asked.append((start, end, number))
        inside = [d for d in self.documents if start <= d["publication_date"] <= end]
        if not inside:
            return json.dumps({"count": 0, "description": "No documents"})
        shown = inside[(number - 1) * self.per_page : number * self.per_page]
        return page(*shown, count=len(inside), pages=-(-len(inside) // self.per_page))


class RulesCase(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        self.addCleanup(self.conn.close)
        self.addCleanup(setattr, register, "fetch", register.fetch)

    def serve(self, *documents, per_page=1000):
        register.fetch = Register(documents, per_page)
        return register.fetch

    def one(self, sql, *params):
        return tuple(self.conn.execute(sql, params).fetchone())


class AddressTests(unittest.TestCase):
    def test_the_list_asks_for_rules_and_presidential_documents_but_not_notices(self):
        url = ep.DOCUMENTS.format(start="2025-01-01", end="2025-01-31", page=1)
        self.assertEqual(url.count("conditions%5Btype%5D%5B%5D="), 3)
        for kind in ("PRORULE", "RULE", "PRESDOCU"):
            self.assertIn(f"conditions%5Btype%5D%5B%5D={kind}&", url)
        self.assertNotIn("NOTICE", url)

    def test_every_stored_column_is_asked_for(self):
        asked = set(ep.DOCUMENT_FIELDS)
        self.assertLessEqual(set(register.PLAIN_COLUMNS) | set(register.LIST_COLUMNS), asked)
        self.assertLessEqual({"regulation_id_numbers", "regulation_id_number_info", "agencies", "president"}, asked)

    def test_a_date_range_is_split_at_each_month(self):
        self.assertEqual(
            register.months(date(2025, 11, 20), date(2026, 1, 5)),
            [
                (date(2025, 11, 20), date(2025, 11, 30)),
                (date(2025, 12, 1), date(2025, 12, 31)),
                (date(2026, 1, 1), date(2026, 1, 5)),
            ],
        )
        self.assertEqual(register.months(date(2025, 3, 4), date(2025, 3, 4)), [(date(2025, 3, 4), date(2025, 3, 4))])
        self.assertEqual(register.months(date(2025, 3, 4), date(2025, 3, 3)), [])


class StoringTests(RulesCase):
    def test_a_document_is_stored_as_the_register_gives_it(self):
        self.serve(PROPOSED)
        register.sync_span(self.conn, date(2025, 1, 1), date(2025, 1, 31))
        row = self.conn.execute("SELECT * FROM federal_register_documents").fetchone()
        stored = dict(zip(row.keys(), row))
        self.assertEqual(stored.pop("docket_ids"), ["CMS-1234-P"])
        self.assertEqual(stored.pop("topics"), ["Health facilities", "Medicare"])
        self.assertEqual(
            stored.pop("cfr_references"), [{"chapter": None, "citation_url": None, "part": "410", "title": 42}]
        )
        self.assertTrue(stored.pop("fetched_at"))
        expected = {c: PROPOSED[c] for c in register.PLAIN_COLUMNS}
        self.assertEqual(
            stored,
            expected
            | {
                "document_number": "2025-01111",
                "significant": None,
                "president": "joe-biden",
                "correction_of_number": None,
            },
        )

    def test_each_agency_is_kept_in_order_even_one_the_register_has_no_number_for(self):
        self.serve(PROPOSED)
        register.sync_span(self.conn, date(2025, 1, 1), date(2025, 1, 31))
        rows = self.conn.execute(
            "SELECT position, agency_id, raw_name FROM federal_register_document_agencies ORDER BY position"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in rows],
            [
                (1, 221, "DEPARTMENT OF HEALTH AND HUMAN SERVICES"),
                (2, 45, "Centers for Medicare & Medicaid Services"),
                (3, None, "Office of the Secretary"),
            ],
        )

    def test_a_proposed_rule_and_its_final_rule_share_a_rin(self):
        self.serve(PROPOSED, FINAL, ORDER, CORRECTION)
        jobs.federal_rules_job(self.conn, today=date(2025, 2, 28))
        rows = self.conn.execute(
            "SELECT d.type, d.document_number, r.priority_category FROM federal_register_document_rins r"
            " JOIN federal_register_documents d USING (document_number) WHERE r.rin = '0938-AV00' ORDER BY 1"
        ).fetchall()
        self.assertEqual(
            [tuple(r) for r in rows],
            [
                ("Proposed Rule", "2025-01111", "Section 3(f)(1) Significant"),
                ("Rule", "2025-09999", "Section 3(f)(1) Significant"),
            ],
        )

    def test_a_rin_the_register_gives_no_details_for_is_still_stored(self):
        self.serve(PROPOSED | {"regulation_id_number_info": {"0938-AV00": None}})
        register.sync_span(self.conn, date(2025, 1, 1), date(2025, 1, 31))
        self.assertEqual(self.one("SELECT rin, title FROM federal_register_document_rins"), ("0938-AV00", None))

    def test_a_presidential_document_keeps_its_numbers_and_a_correction_names_what_it_corrects(self):
        self.serve(FINAL, ORDER, CORRECTION)
        register.sync_span(self.conn, date(2025, 2, 1), date(2025, 2, 28))
        self.assertEqual(
            self.one(
                "SELECT subtype, signing_date, executive_order_number, president, significant, docket_ids::text"
                " FROM federal_register_documents WHERE document_number = '2025-02222'"
            ),
            ("Executive Order", "2025-02-05", "14200", "donald-trump", None, "[]"),
        )
        self.assertEqual(
            self.one(
                "SELECT c.correction_of, o.document_number, o.significant FROM federal_register_documents c"
                " JOIN federal_register_documents o ON o.document_number = c.correction_of_number"
            ),
            ("https://www.federalregister.gov/api/v1/documents/2025-09999", "2025-09999", 1),
        )

    def test_agencies_are_stored_with_their_parent(self):
        self.serve()
        self.assertEqual(register.sync_agencies(self.conn), 2)
        self.assertEqual(
            self.one("SELECT parent_id, short_name, agency_url FROM federal_register_agencies WHERE id = 45"),
            (221, "CMS", ""),
        )


class PagingTests(RulesCase):
    def test_every_page_of_a_span_is_read(self):
        documents = [PROPOSED | {"document_number": f"2025-0{n}"} for n in range(5)]
        served = self.serve(*documents, per_page=2)
        self.assertEqual(register.sync_span(self.conn, date(2025, 1, 1), date(2025, 1, 31)), 5)
        self.assertEqual([p for _, _, p in served.asked], [1, 2, 3])

    def test_a_span_that_comes_back_short_is_refused_and_nothing_is_stored(self):
        register.fetch = lambda conn, source, url, **k: page(PROPOSED, count=10001, pages=1)
        with self.assertRaises(ValueError):
            register.sync_span(self.conn, date(2025, 1, 1), date(2025, 1, 31))
        self.conn.rollback()
        self.assertEqual(self.one("SELECT COUNT(*) FROM federal_register_documents"), (0,))

    def test_an_error_page_is_refused(self):
        with self.assertRaises(ValueError):
            register.parse_page(json.dumps({"errors": {"type": "is invalid"}}))


class JobTests(RulesCase):
    def test_an_empty_database_is_filled_month_by_month_from_the_first_day_of_2025(self):
        served = self.serve(PROPOSED, FINAL, ORDER)
        result = jobs.federal_rules_job(self.conn, today=date(2025, 3, 9))
        self.assertEqual(result, {"agencies": 2, "documents": 3, "from": "2025-01-01"})
        self.assertEqual(
            served.asked,
            [("2025-01-01", "2025-01-31", 1), ("2025-02-01", "2025-02-28", 1), ("2025-03-01", "2025-03-09", 1)],
        )

    def test_a_later_run_asks_only_for_the_days_since_two_weeks_before_the_newest_document(self):
        self.serve(PROPOSED, FINAL, ORDER)
        jobs.federal_rules_job(self.conn, today=date(2025, 2, 10))
        served = self.serve(PROPOSED, FINAL, ORDER)
        result = jobs.federal_rules_job(self.conn, today=date(2025, 3, 2))
        self.assertEqual(result, {"agencies": 2, "documents": 2, "from": "2025-01-27"})
        self.assertEqual(
            served.asked,
            [("2025-01-27", "2025-01-31", 1), ("2025-02-01", "2025-02-28", 1), ("2025-03-01", "2025-03-02", 1)],
        )

    def test_a_backfill_starts_over_from_the_first_day(self):
        self.serve(PROPOSED, FINAL, ORDER)
        jobs.federal_rules_job(self.conn, today=date(2025, 2, 10))
        self.assertEqual(
            jobs.federal_rules_job(self.conn, backfill=True, today=date(2025, 2, 10))["from"], "2025-01-01"
        )

    def test_a_recheck_picks_up_what_the_register_set_or_changed_later(self):
        self.serve(PROPOSED)
        jobs.federal_rules_job(self.conn, today=date(2025, 1, 15))
        later = PROPOSED | {
            "significant": True,
            "comments_close_on": "2025-04-16",
            "regulation_id_numbers": ["0938-AV01"],
            "regulation_id_number_info": {},
            "agencies": PROPOSED["agencies"][:1],
        }
        self.serve(later)
        jobs.federal_rules_job(self.conn, today=date(2025, 1, 20))
        self.assertEqual(
            self.one("SELECT COUNT(*), MAX(significant), MAX(comments_close_on) FROM federal_register_documents"),
            (1, 1, "2025-04-16"),
        )
        self.assertEqual(self.one("SELECT COUNT(*), MAX(rin) FROM federal_register_document_rins"), (1, "0938-AV01"))
        self.assertEqual(self.one("SELECT COUNT(*) FROM federal_register_document_agencies"), (1,))


if __name__ == "__main__":
    unittest.main()
