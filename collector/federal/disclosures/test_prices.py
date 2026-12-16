import json
import time
import unittest
from datetime import date, datetime, timedelta, timezone

from core.db import connect
from federal.disclosures import prices


def chart(start, closes):
    days = [datetime.combine(start + timedelta(days=i), datetime.min.time(), timezone.utc) for i in range(len(closes))]
    stamps = [int(d.timestamp()) + 14 * 3600 for d in days]
    return json.dumps(
        {
            "chart": {
                "result": [
                    {
                        "meta": {"gmtoffset": -18000},
                        "timestamp": stamps,
                        "indicators": {"quote": [{"close": closes}], "adjclose": [{"adjclose": closes}]},
                    }
                ]
            }
        }
    )


def add_trade(conn, seq, ticker, kind, day, lo=1001, hi=15000, who="A000001"):
    conn.execute(
        "INSERT INTO ptr_filings (filing_id, year, status, source_url) VALUES ('f1', 2025, 'parsed', 'x') ON CONFLICT DO NOTHING"
    )
    conn.execute(
        "INSERT INTO stock_trades (filing_id, seq, bioguide_id, asset, ticker, transaction_type, trade_date,"
        " amount_min, amount_max) VALUES ('f1', ?, ?, ?, ?, ?, ?, ?, ?)",
        (seq, who, ticker, ticker, kind, day, lo, hi),
    )


class PriceTests(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        self.start = date(2025, 1, 1)
        self.pages = {
            "SPY": chart(self.start, [100.0] * 40 + [110.0] * 260),
            "AAA": chart(self.start, [100.0] * 40 + [150.0] * 260),
            "BBB": chart(self.start, [100.0] * 40 + [50.0] * 260),
            "ZZZ": json.dumps({"chart": {"result": None, "error": {"code": "Not Found"}}}),
        }
        self.asked = []

    def get(self, url):
        symbol = url.split("/chart/")[1].split("?")[0]
        self.asked.append(symbol)
        return self.pages[symbol]

    def test_parse_chart_uses_exchange_day_and_skips_gaps(self):
        rows = prices.parse_chart(chart(self.start, [10.0, None, 12.0]))
        self.assertEqual(rows, [("2025-01-01", 10.0), ("2025-01-03", 12.0)])
        self.assertIsNone(prices.parse_chart(self.pages["ZZZ"]))

    def test_scores_buys_and_sales_against_spy(self):
        add_trade(self.conn, 1, "AAA", "purchase", "2025-01-10", 1_000_001, 5_000_000)
        add_trade(self.conn, 2, "BBB", "sale", "2025-01-10")
        add_trade(self.conn, 3, "ZZZ", "purchase", "2025-01-10")
        add_trade(self.conn, 4, "AAA", "exchange", "2025-01-10")
        result = prices.sync(self.conn, time.time() + 60, 50, today=date(2025, 10, 1), get=self.get)
        self.assertEqual(self.asked[0], "SPY")
        self.assertEqual((result["fetched"], result["unknown"]), (4, 1))
        scores = dict(
            self.conn.execute("SELECT ticker, score_91 FROM trade_scores WHERE ticker IN ('AAA','BBB')").fetchall()
        )
        self.assertAlmostEqual(scores["AAA"], 40.0)
        self.assertAlmostEqual(scores["BBB"], 60.0)
        perf = self.conn.execute("SELECT * FROM member_trade_performance").fetchone()
        self.assertEqual((perf["scored"], perf["buys_scored"], perf["sales_scored"]), (2, 1, 1))
        self.assertEqual(perf["hit_rate_3m"], 100.0)
        self.assertAlmostEqual(perf["dollar_score_3m"], 40.0, delta=0.5)

    def test_options_are_not_scored_as_shares(self):
        add_trade(self.conn, 1, "AAA", "purchase", "2025-01-10")
        add_trade(self.conn, 2, "AAA", "purchase", "2025-01-10")
        self.conn.execute("UPDATE stock_trades SET asset_type = 'OP' WHERE seq = 2")
        prices.sync(self.conn, time.time() + 60, 50, today=date(2025, 10, 1), get=self.get)
        self.assertEqual([r["seq"] for r in self.conn.execute("SELECT seq FROM trade_scores")], [1])

    def test_open_windows_are_null_and_only_recent_tickers_refresh(self):
        add_trade(self.conn, 1, "AAA", "purchase", "2025-09-20")
        prices.sync(self.conn, time.time() + 60, 50, today=date(2025, 10, 1), get=self.get)
        row = self.conn.execute("SELECT r30, r91 FROM trade_returns").fetchone()
        self.assertIsNone(row["r91"])
        self.asked.clear()
        prices.sync(self.conn, time.time() + 60, 50, today=date(2025, 10, 1), get=self.get)
        self.assertEqual(self.asked, [])
        prices.sync(self.conn, time.time() + 60, 50, today=date(2026, 9, 1), get=self.get)
        self.assertNotIn("AAA", self.asked)

    def test_budget_and_odd_tickers(self):
        add_trade(self.conn, 1, "AAA", "purchase", "2025-01-10")
        add_trade(self.conn, 2, "--", "purchase", "2025-01-10")
        add_trade(self.conn, 3, "BBB", "purchase", "2025-01-10")
        result = prices.sync(self.conn, time.time() + 60, 2, today=date(2025, 10, 1), get=self.get)
        self.assertEqual((result["fetched"], result["left"]), (2, 1))
        self.assertEqual(prices.yahoo_symbol("BRK.B"), "BRK-B")


if __name__ == "__main__":
    unittest.main()
