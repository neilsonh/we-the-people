import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from core.db import connect
from federal.disclosures import scans


def row(**kw):
    base = {"owner": "SP", "asset": "APPLE INC CMN", "type": "P", "date": "01/22/25", "notified": "02/04/25"}
    return base | {"amount": "A"} | kw


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.checked = self.data / "checked.json"
        self.checked.write_text("{}")
        for target, value in (("DATA", self.data), ("CHECKED_FILE", self.checked), ("setting", lambda name: None)):
            patch = mock.patch.object(scans, target, value)
            patch.start()
            self.addCleanup(patch.stop)

    def filing(self, filing_id, status="paper"):
        self.conn.execute(
            "INSERT INTO ptr_filings (filing_id, year, filing_date, status, source_url, bioguide_id)"
            " VALUES (?, 2025, '2025-02-06', ?, 'u', 'K1')",
            (filing_id, status),
        )

    def electronic(self, *pairs):
        self.filing("2001", "parsed")
        self.conn.executemany(
            "INSERT INTO stock_trades (filing_id, seq, asset, asset_type, ticker, transaction_type)"
            " VALUES ('2001', ?, ?, 'ST', ?, 'purchase')",
            [(i, *p) for i, p in enumerate(pairs)],
        )

    def reading(self, filing_id, rows, handwritten=False):
        folder = self.data / "raw" / "ptr" / "2025"
        folder.mkdir(parents=True, exist_ok=True)
        page = {"rows": rows, "handwritten": handwritten, "turns": ["top"], "cost": 0.001}
        out = {"filing_id": filing_id, "model": scans.MODEL, "pages": [page]}
        (folder / f"{filing_id}.scan.json").write_text(json.dumps(out))

    def sync(self):
        return scans.sync(self.conn, time.time() + 60, 10)

    def status(self, filing_id):
        sql = "SELECT status, trades, read_by, error FROM ptr_filings WHERE filing_id=?"
        return tuple(self.conn.execute(sql, (filing_id,)).fetchone())

    def test_doubtful_rows_are_held_back_not_guessed(self):
        bad = [
            row(date="?"),
            row(date="02/30/25"),
            row(date="03/01/25"),
            row(date="01/22/15"),
            row(type="?"),
            row(amount="?"),
            row(owner="X"),
            row(asset="?"),
        ]
        good, held = scans.check_rows([row(), *bad], "2025-02-06")
        self.assertEqual((len(good), held), (1, len(bad)))
        self.assertEqual(good[0]["trade_date"], "2025-01-22")
        self.assertEqual((good[0]["amount_min"], good[0]["amount_max"]), (1001, 15000))

    def test_bad_notified_date_is_dropped_but_the_trade_stays(self):
        for notified in ("?", "", "01/01/25", "09/09/25"):
            good, held = scans.check_rows([row(notified=notified, owner="")], "2025-02-06")
            self.assertEqual((held, good[0]["notified_date"], good[0]["owner"]), (0, None, None))

    def test_typed_filing_is_saved_with_tickers_and_reader(self):
        self.electronic(("Apple Inc. - Common Stock (AAPL)", "AAPL"))
        self.filing("8001")
        self.reading("8001", [row(), row(amount="?")])
        self.assertEqual(self.sync()["trades"], 1)
        status, n, read_by, error = self.status("8001")
        self.assertEqual((status, n, read_by), ("parsed", 1, scans.MODEL))
        self.assertIn("1 rows held back", error)
        t = self.conn.execute("SELECT * FROM stock_trades WHERE filing_id='8001'").fetchone()
        self.assertEqual((t["ticker"], t["asset_type"], t["bioguide_id"]), ("AAPL", "ST", "K1"))

    def test_handwritten_filing_waits_for_a_person_and_checked_rows_win(self):
        self.filing("8002")
        self.reading("8002", [row()], handwritten=True)
        self.sync()
        self.assertEqual(self.status("8002")[:2], ("review", None))
        self.checked.write_text(json.dumps({"8002": [row(date="01/23/25")], "8003": []}))
        self.filing("8003")
        self.sync()
        self.assertEqual(self.status("8002")[:3], ("parsed", 1, "checked"))
        self.assertEqual(self.status("8003")[:3], ("no_trades_found", 0, "checked"))

    def test_without_a_key_unread_filings_stay_paper(self):
        self.filing("8004")
        self.assertEqual(self.sync()["no_key"], 1)
        self.assertEqual(self.status("8004")[0], "paper")

    def test_names_match_only_when_one_ticker_fits(self):
        self.electronic(
            ("Alphabet Inc. - Class A Common Stock (GOOGL)", "GOOGL"),
            ("Alphabet Inc. - Class C Capital Stock (GOOG)", "GOOG"),
            ("Moody's Corporation Common Stock (MCO)", "MCO"),
            ("Walt Disney Company (The) Common Stock (DIS)", "DIS"),
            ("JP Morgan Chase & Co. Common Stock (JPM)", "JPM"),
            ("Meta Platforms, Inc. - Class A Common Stock (META)", "META"),
        )
        names = scans.ticker_names(self.conn)
        for asset, want in {
            "ALPHABET INC. CMN CLASS A": ("ST", "GOOGL"),
            "ALPHABET INC": (None, None),
            "MOODY'S CORPORATION CMN": ("ST", "MCO"),
            "WALT DISNEY COMPANY (THE) CMN": ("ST", "DIS"),
            "META PLATFORMS INC": ("ST", "META"),
            "META PLATFORMS INC-CLASS A CMN CLASS A": ("ST", "META"),
            "GE Vernova LLC (GEV)": ("ST", "GEV"),
            "SPDR S&P 500 ETF - SPY": ("ST", "SPY"),
            "CALL/META FLEX EURO PM 690 EXP 10/02/2026": ("OP", None),
            "JP MORGAN CHASE & CO LINKED TO S&P 500 INDEX": (None, None),
            "US TREASURY BILL": (None, None),
        }.items():
            self.assertEqual(scans.identify(asset, names), want, asset)

    def test_sideways_page_is_turned_until_upright(self):
        from PIL import Image

        answers = [{"top": "left"}, {"top": "bottom"}, {"top": "top"}, {"rows": [row()], "handwritten": False}]
        sizes = []

        def ask(conn, prompt, image, schema, key):
            sizes.append(image.size)
            return answers.pop(0), 0.001

        with mock.patch.object(scans, "ask", ask):
            page = scans.read_page(self.conn, Image.new("L", (80, 100)), "k")
        self.assertEqual(page["turns"], ["left", "bottom", "top"])
        self.assertEqual(sizes[-1], (100, 80))
        self.assertAlmostEqual(page["cost"], 0.004)

    def answer(self, content):
        return json.dumps(
            {"choices": [{"finish_reason": "stop", "message": {"content": content}}], "usage": {"cost": 0.001}}
        )

    def test_garbled_answer_is_asked_again(self):
        from PIL import Image

        replies = [self.answer('{"top": "to'), self.answer('{"top": "top"}')]
        with mock.patch.object(scans, "fetch", lambda *a, **k: replies.pop(0)):
            answer, cost = scans.ask(self.conn, "p", Image.new("L", (10, 10)), scans.TOP_SCHEMA, "k")
        self.assertEqual(answer, {"top": "top"})
        self.assertAlmostEqual(cost, 0.002)

    def test_answer_garbled_every_time_is_an_io_error(self):
        from PIL import Image

        with mock.patch.object(scans, "fetch", lambda *a, **k: self.answer('{"rows": [{"asset": "Ap')):
            with self.assertRaises(IOError):
                scans.ask(self.conn, "p", Image.new("L", (10, 10)), scans.TOP_SCHEMA, "k")

    def test_one_unreadable_filing_does_not_stop_the_others(self):
        self.filing("8005")
        self.filing("8006")
        self.reading("8006", [row()])
        scans.setting = lambda name: "key"

        def broken(conn, f, reading, path, key):
            raise IOError("openrouter: answer is not JSON")

        with mock.patch.object(scans, "read_filing", broken):
            result = self.sync()
        self.assertEqual((result["failed"], result["read"]), (1, 1))
        self.assertEqual(self.status("8005")[0], "paper")
        self.assertIn("not JSON", self.status("8005")[3])


class CheckedFileTests(unittest.TestCase):
    def test_every_checked_row_passes_the_checks(self):
        for filing_id, rows in json.loads(scans.CHECKED_FILE.read_text()).items():
            self.assertEqual(scans.check_rows(rows, "2026-12-31")[1], 0, filing_id)


if __name__ == "__main__":
    unittest.main()
