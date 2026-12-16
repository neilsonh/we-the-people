import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

os.environ.setdefault("WE_THE_PEOPLE_DATA", tempfile.mkdtemp())

from federal.bills import billstatus


def bill_with(*titles):
    items = "".join(f"<item><titleType>{kind}</titleType><title>{title}</title></item>" for kind, title in titles)
    return ET.fromstring(f"<bill><titles>{items}</titles></bill>")


class ShortTitleTests(unittest.TestCase):
    def test_renamed_bill_takes_its_current_name(self):
        bill = bill_with(
            ("Short Titles from ENR (Enrolled) bill text", "Bipartisan American Affordability and Jobs Act of 2026"),
            ("Display Title", "Bipartisan American Affordability and Jobs Act of 2026"),
            ("Short Title(s) as Introduced", "Survivor Justice Tax Prevention Act"),
            ("Official Title as Introduced", "To amend the Internal Revenue Code of 1986"),
        )
        self.assertEqual(billstatus.current_short_title(bill), "Bipartisan American Affordability and Jobs Act of 2026")

    def test_newest_short_title_when_display_title_is_the_official_one(self):
        bill = bill_with(
            ("Display Title", "To amend title 10"),
            ("Short Title(s) as Reported to House", "Newer Name Act"),
            ("Short Title(s) as Introduced", "Old Name Act"),
        )
        self.assertEqual(billstatus.current_short_title(bill), "Newer Name Act")

    def test_no_short_title(self):
        bill = bill_with(("Display Title", "To amend title 10"), ("Official Title as Introduced", "To amend title 10"))
        self.assertIsNone(billstatus.current_short_title(bill))


if __name__ == "__main__":
    unittest.main()
