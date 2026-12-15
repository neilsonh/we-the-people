import unittest

from house_disclosures.values import INCOME_BRACKETS, find_ticker, parse_bracket, parse_date


class Brackets(unittest.TestCase):
    def test_official_ranges(self):
        self.assertEqual(parse_bracket("$1,001 - $15,000"), (1001, 15000, None))
        self.assertEqual(parse_bracket("$15,001 -  $50,000"), (15001, 50000, None))
        self.assertEqual(parse_bracket("Over $50,000,000"), (50_000_001, None, None))
        self.assertEqual(parse_bracket("Spouse/DC Over $1,000,000"), (1_000_001, None, None))
        self.assertEqual(parse_bracket("None"), (0, 0, None))

    def test_unofficial_and_exact(self):
        self.assertEqual(parse_bracket("$1,000 - $15,000")[2], "not_official_bracket")
        self.assertEqual(parse_bracket("$800.00"), (800, 800, "exact figure, not a bracket"))
        self.assertEqual(parse_bracket("$4,521", INCOME_BRACKETS, allow_exact=True), (4521, 4521, None))
        self.assertEqual(parse_bracket("Not Applicable"), (None, None, None))
        self.assertEqual(parse_bracket("")[2], "missing")
        self.assertEqual(parse_bracket("lots")[2], "unparsed")

    def test_income_brackets(self):
        self.assertEqual(parse_bracket("$201 - $1,000", INCOME_BRACKETS, True), (201, 1000, None))
        self.assertEqual(parse_bracket("Over $5,000,000", INCOME_BRACKETS, True), (5_000_001, None, None))


class Dates(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(parse_date("02/10/2026"), ("2026-02-10", None))
        self.assertEqual(parse_date("6/9/2022"), ("2022-06-09", None))
        self.assertEqual(parse_date("02/30/2026"), (None, "invalid"))
        self.assertEqual(parse_date("Monthly"), (None, "unparsed"))


class Tickers(unittest.TestCase):
    def test_tickers(self):
        self.assertEqual(find_ticker("Berkshire Hathaway Inc. New Common Stock (BRK.B)"), "BRK.B")
        self.assertEqual(find_ticker("AT&T Inc. 5.000% Preferred Stock, Series A (T$A)"), "T$A")
        self.assertEqual(find_ticker("Deere & Company Common Stock (DE)"), "DE")
        self.assertEqual(find_ticker("FIG (NYSE)"), None)
        self.assertEqual(find_ticker("Fixed Annuity Sponsored Under IRS 403(B)"), None)
        self.assertEqual(find_ticker("Vanguard Federal Market Fund(VMFXX)"), "VMFXX")
        self.assertEqual(find_ticker("AMER FUNDS CAPITAL WORLD GROWTH FUND CL A [CWGIX]"), "CWGIX")
        self.assertEqual(find_ticker("US Treasury Bill - Due 12/31/2025 - 91282CJS1"), None)


if __name__ == "__main__":
    unittest.main()
