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

    def test_name_of_one_portion_is_not_the_name_of_the_bill(self):
        portion = (
            "Short Titles for portions of this bill from ENR (Enrolled) bill text",
            "FEHB Protection Act of 2025",
        )
        whole = ("Short Title(s) as Passed House", "One Big Beautiful Bill Act")
        self.assertEqual(billstatus.current_short_title(bill_with(portion, whole)), "One Big Beautiful Bill Act")
        self.assertIsNone(billstatus.current_short_title(bill_with(portion)))

    def test_no_short_title(self):
        bill = bill_with(("Display Title", "To amend title 10"), ("Official Title as Introduced", "To amend title 10"))
        self.assertIsNone(billstatus.current_short_title(bill))


class OfficialTitleTests(unittest.TestCase):
    def test_introduced_title_when_nothing_changed(self):
        bill = bill_with(("Display Title", "Bay Act"), ("Official Title as Introduced", "To study the bay."))
        self.assertEqual(billstatus.current_official_title(bill), "To study the bay.")

    def test_rewritten_bill_takes_its_amended_title(self):
        bill = bill_with(
            ("Official Titles as Amended by Senate", "An act to impose sanctions."),
            ("Official Title from EH (Engrossed in House) bill text", "To allow a deduction."),
            ("Official Title as Introduced", "To allow a deduction."),
        )
        self.assertEqual(billstatus.current_official_title(bill), "An act to impose sanctions.")

    def test_amended_title_wins_when_the_introduced_one_is_listed_first(self):
        bill = bill_with(
            ("Official Title as Introduced", "To establish a mandatory program."),
            ("Official Titles as Amended by House", "To establish a program."),
        )
        self.assertEqual(billstatus.current_official_title(bill), "To establish a program.")

    def test_enacted_title_wins(self):
        bill = bill_with(
            ("Official Titles as Amended by Senate", "Amended."), ("Official Title as Enacted", "Enacted.")
        )
        self.assertEqual(billstatus.current_official_title(bill), "Enacted.")


if __name__ == "__main__":
    unittest.main()
