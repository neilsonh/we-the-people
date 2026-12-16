import bisect
import json
import re
from datetime import date, datetime, timedelta, timezone

from core.fetch import fetch
from federal.disclosures.endpoints import YAHOO_CHART

SOURCE = "yahoo-finance"
BENCHMARK = "SPY"
HORIZONS = (30, 91, 182)
REFRESH_DAYS = 200
RETRY_UNKNOWN_DAYS = 30
START = date(2014, 1, 1)
TICKER = re.compile(r"^[A-Z]{1,5}([.-][A-Z])?$")


def yahoo_symbol(ticker):
    return ticker.replace(".", "-")


def parse_chart(text):
    result = (json.loads(text).get("chart") or {}).get("result")
    if not result:
        return None
    r = result[0]
    stamps = r.get("timestamp") or []
    ind = r.get("indicators") or {}
    closes = ((ind.get("adjclose") or [{}])[0].get("adjclose")) or ((ind.get("quote") or [{}])[0].get("close")) or []
    offset = (r.get("meta") or {}).get("gmtoffset") or 0
    rows = {}
    for ts, close in zip(stamps, closes):
        if close:
            rows[datetime.fromtimestamp(ts + offset, timezone.utc).date().isoformat()] = round(close, 4)
    return sorted(rows.items()) or None


def due_tickers(conn, today):
    recent = (today - timedelta(days=REFRESH_DAYS)).isoformat()
    retry = (today - timedelta(days=RETRY_UNKNOWN_DAYS)).isoformat()
    fresh = today.isoformat()
    rows = conn.execute(
        """SELECT t.ticker, MIN(t.trade_date) AS first, MAX(t.trade_date) AS last, COUNT(*) AS n,
                  p.status, p.checked_at
           FROM stock_trades t LEFT JOIN price_tickers p ON p.ticker = t.ticker
           WHERE t.ticker IS NOT NULL AND t.trade_date IS NOT NULL GROUP BY t.ticker, p.status, p.checked_at
           ORDER BY n DESC"""
    ).fetchall()
    due = []
    for ticker, _first, last, _n, status, checked in rows:
        if not TICKER.match(ticker) or ticker == BENCHMARK:
            continue
        checked_today = checked and checked[:10] >= fresh
        if status is None or (status == "ok" and last >= recent and not checked_today):
            due.append(ticker)
        elif status == "unknown" and checked[:10] < retry:
            due.append(ticker)
    spy = conn.execute("SELECT checked_at FROM price_tickers WHERE ticker = ?", (BENCHMARK,)).fetchone()
    if spy is None or spy[0][:10] < fresh:
        due.insert(0, BENCHMARK)
    return due


def save_prices(conn, ticker, rows, stamp):
    if rows:
        conn.executemany(
            "INSERT INTO stock_prices (ticker, day, close) VALUES (?, ?, ?)"
            " ON CONFLICT (ticker, day) DO UPDATE SET close = excluded.close",
            [(ticker, d, c) for d, c in rows],
        )
    conn.execute(
        """INSERT INTO price_tickers (ticker, status, first_day, last_day, checked_at) VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(ticker) DO UPDATE SET status = excluded.status, first_day = excluded.first_day,
           last_day = excluded.last_day, checked_at = excluded.checked_at""",
        (ticker, "ok" if rows else "unknown", rows[0][0] if rows else None, rows[-1][0] if rows else None, stamp),
    )


def sync(conn, deadline, budget, today=None, get=None):
    import time

    today = today or date.today()
    get = get or (lambda url: fetch(conn, SOURCE, url, missing_ok=True, headers={"Accept": "application/json"}))
    start = int(datetime.combine(START, datetime.min.time(), timezone.utc).timestamp())
    end = int(datetime.combine(today + timedelta(days=1), datetime.min.time(), timezone.utc).timestamp())
    due = due_tickers(conn, today)
    fetched = unknown = 0
    for ticker in due[:budget]:
        if time.time() > deadline:
            break
        text = get(YAHOO_CHART.format(symbol=yahoo_symbol(ticker), start=start, end=end))
        rows = parse_chart(text) if text else None
        save_prices(conn, ticker, rows, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        conn.commit()
        fetched += 1
        unknown += rows is None
    scored = compute_returns(conn)
    conn.commit()
    return {"tickers_due": len(due), "fetched": fetched, "unknown": unknown, "left": len(due) - fetched, **scored}


def compute_returns(conn):
    series = {}
    for ticker, day, close in conn.execute("SELECT ticker, day, close FROM stock_prices ORDER BY ticker, day"):
        days, closes = series.setdefault(ticker, ([], []))
        days.append(day)
        closes.append(close)
    spy = series.get(BENCHMARK)
    conn.execute("DELETE FROM trade_returns")
    if not spy:
        return {"trades_scored": 0}

    def at(s, day):
        i = bisect.bisect_left(s[0], day)
        return (s[0][i], s[1][i]) if i < len(s[0]) else (None, None)

    def later(s, base_day, days):
        target = (date.fromisoformat(base_day) + timedelta(days=days)).isoformat()
        return at(s, target)[1] if target <= s[0][-1] else None

    rows = []
    trades = conn.execute(
        "SELECT filing_id, seq, ticker, trade_date FROM stock_trades WHERE ticker IS NOT NULL AND trade_date IS NOT NULL"
    )
    for filing_id, seq, ticker, trade_date in trades:
        s = series.get(ticker)
        if not s:
            continue
        base_day, base = at(s, trade_date)
        if base is None or (date.fromisoformat(base_day) - date.fromisoformat(trade_date)).days > 5:
            continue
        spy_base = at(spy, base_day)[1]
        if spy_base is None:
            continue
        out = [filing_id, seq, ticker, base_day, base]
        for h in HORIZONS:
            p, q = later(s, base_day, h), later(spy, base_day, h)
            ok = p is not None and q is not None
            out += [round(100 * (p / base - 1), 2) if ok else None, round(100 * (q / spy_base - 1), 2) if ok else None]
        rows.append(out)
    conn.executemany("INSERT INTO trade_returns VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    return {"trades_scored": len(rows)}
