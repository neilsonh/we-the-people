import html
import json
import re
import time
import unicodedata
from datetime import date, datetime, timedelta

import scraper
from core.fetch import DELAY, Blocked, archive, paused_until, record_block, record_success
from core.settings import setting
from federal.disclosures import networth, trades
from federal.disclosures.endpoints import SENATE_EFD as BASE
from federal.disclosures.endpoints import SENATE_EFD_HOME as HOME
from house_disclosures.values import parse_bracket

SOURCE = "efdsearch.senate.gov"
PROFILE = "senate-efd"
START = "2025-01-01"
OVERLAP_DAYS = 3
WINDOW_DAYS = 31
PAGE = 100
PTR_REPORTS = "[11]"
ANNUAL_REPORTS = "[7]"
SENATORS = "[1]"

TYPES = {
    "purchase": "purchase",
    "sale (full)": "sale",
    "sale": "sale",
    "sale (partial)": "sale_partial",
    "exchange": "exchange",
}
OWNERS = {"self": None, "spouse": "SP", "joint": "JT", "child": "DC", "dependent child": "DC"}
ANNUAL_OWNERS = {
    "self": "self",
    "spouse": "spouse",
    "joint": "joint",
    "child": "dependent",
    "dependent child": "dependent",
}
ASSET_TYPES = {
    "stock": "ST",
    "stock option": "OP",
    "corporate bond": "CS",
    "municipal security": "GS",
    "government security": "GS",
    "mutual fund": "MF",
    "exchange traded fund": "EF",
    "etf": "EF",
    "other securities": "OT",
    "cryptocurrency": "CT",
    "non-public stock": "OT",
}
ANNUAL_ASSET_TYPES = [
    ("stock option", "OP"),
    ("stock", "ST"),
    ("exchange traded fund", "EF"),
    ("etf", "EF"),
    ("mutual fund", "MF"),
    ("bank deposit", "BA"),
    ("real estate", "RP"),
    ("government securities", "GS"),
    ("municipal", "GS"),
    ("corporate bond", "CS"),
    ("cryptocurrency", "CT"),
]

TAG = re.compile(r"<[^>]+>")
ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
CELL = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
SECTION = re.compile(r"<section[^>]*>(.*?)</section>", re.S | re.I)
HEADING = re.compile(r"<h3[^>]*>(.*?)</h3>", re.S | re.I)
TABLE = re.compile(r"<table[^>]*>(.*?)</table>", re.S | re.I)
LINK = re.compile(r'href="(/search/view/(ptr|paper|annual)/([0-9a-fA-F-]{8,})/?)"')
FILED = re.compile(r"Filed\s+(\d\d/\d\d/\d{4})")
CALENDAR = re.compile(r"Calendar\s+(\d{4})")
CHALLENGE = re.compile(r"Powered and protected by|chlgeId|bm-verify|_sec/cp_challenge", re.I)
SUFFIX = re.compile(r",?\s+(jr|sr|ii|iii|iv)\.?$", re.I)
TICKER = re.compile(r"^([A-Z][A-Z.]{0,5})\s*-\s*\S")

SEARCH = """async ([token, form]) => {
  const r = await fetch("/search/report/data/", {method: "POST", body: new URLSearchParams(form),
    headers: {"X-CSRFToken": token, "X-Requested-With": "XMLHttpRequest", "Accept": "application/json"}});
  return [r.status, await r.text()];
}"""
TOKEN = (
    "() => (document.querySelector('input[name=csrfmiddlewaretoken]') || {}).value"
    " || (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || null"
)


def text(fragment):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", fragment or ""))).strip()


def mdy(value):
    return datetime.strptime(value.strip(), "%m/%d/%Y").date().isoformat()


def parse_search(payload):
    out = []
    for row in payload.get("data", []):
        first, last, filer, link, filed = (row + [""] * 5)[:5]
        m = LINK.search(link)
        if not m:
            continue
        out.append(
            {
                "filing_id": m.group(3).lower(),
                "kind": m.group(2),
                "url": BASE + m.group(1),
                "first_name": text(first),
                "last_name": text(last),
                "filer": text(filer),
                "title": text(link),
                "filing_date": mdy(filed) if filed.strip() else None,
            }
        )
    return out


def amount(value):
    value = value.replace("–", "-")
    m = re.search(r"\$([\d,]+)\s*-\s*\$([\d,]+)", value)
    if m:
        return int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))
    m = re.search(r"Over \$([\d,]+)", value, re.I)
    if m:
        return int(m.group(1).replace(",", "")) + 1, None
    return None, None


def table_rows(table):
    rows = ROW.findall(table)
    header = [text(c).lower() for c in CELL.findall(rows[0])] if rows else []
    return header, [[text(c) for c in CELL.findall(r)] for r in rows[1:]]


def columns(header, cells, need):
    col = {name: i for i, name in enumerate(header)}
    missing = [n for n in need if n not in col]
    if missing:
        raise ValueError(f"unexpected table header: {header}")
    return {n: cells[col[n]] for n in need}


def parse_ptr(page):
    table = TABLE.search(page)
    if not table:
        return []
    header, rows = table_rows(table.group(1))
    need = ("transaction date", "owner", "ticker", "asset name", "asset type", "type", "amount")
    out = []
    for cells in rows:
        if len(cells) < len(header):
            continue
        row = columns(header, cells, need)
        kind = TYPES.get(row["type"].lower())
        if kind is None:
            raise ValueError(f"unknown transaction type: {row['type']!r}")
        ticker = row["ticker"]
        ticker = None if ticker in ("", "--", "N/A") else ticker.split()[0]
        low, high = amount(row["amount"])
        owner = row["owner"].lower()
        a_type = row["asset type"]
        out.append(
            {
                "owner": OWNERS.get(owner, owner.upper() or None),
                "asset": row["asset name"],
                "asset_type": ASSET_TYPES.get(a_type.lower(), a_type or None),
                "ticker": ticker,
                "transaction_type": kind,
                "trade_date": mdy(row["transaction date"]),
                "notified_date": None,
                "amount_min": low,
                "amount_max": high,
            }
        )
    return out


def filed_date(page):
    m = FILED.search(text(page))
    return mdy(m.group(1)) if m else None


def sections(page):
    out = {}
    for body in SECTION.findall(page):
        heading = HEADING.search(body)
        table = TABLE.search(body)
        if heading:
            out[text(heading.group(1)).split(".")[0].lower()] = table.group(1) if table else None
    return out


def annual_asset_type(value):
    lowered = value.lower()
    return next((code for word, code in ANNUAL_ASSET_TYPES if word in lowered), value or None)


def parse_annual(page):
    parts, problems = sections(page), []
    if "part 3" not in parts:
        return [], [], ["no Part 3 (assets) on the report"]
    assets, debts, accounts = [], [], {}
    if parts["part 3"]:
        header, rows = table_rows(parts["part 3"])
        for cells in rows:
            row = columns(["#"] + header[1:], cells, ("#", "asset", "asset type", "owner", "value", "income"))
            number, name = row["#"], row["asset"]
            parent = number.split(".")[0] if "." in number else None
            if parent is None:
                accounts[number] = name
            value_low, value_high, _ = parse_bracket(row["value"])
            income_low, income_high, _ = parse_bracket(row["income"])
            if value_low is None and row["value"] not in ("--", "Unascertainable", ""):
                problems.append(f"asset value {row['value']!r}")
            ticker = TICKER.match(name)
            assets.append(
                (
                    ANNUAL_OWNERS.get(row["owner"].lower(), row["owner"].lower() or None),
                    name,
                    annual_asset_type(row["asset type"]),
                    ticker.group(1) if ticker else None,
                    accounts.get(parent) if parent else None,
                    value_low,
                    value_high,
                    row["value"],
                    income_low,
                    income_high,
                )
            )
    if parts.get("part 7"):
        header, rows = table_rows(parts["part 7"])
        for cells in rows:
            row = columns(header, cells, ("incurred", "debtor", "type", "amount", "creditor"))
            low, high, _ = parse_bracket(row["amount"])
            if low is None:
                problems.append(f"debt amount {row['amount']!r}")
            debts.append(
                (
                    ANNUAL_OWNERS.get(row["debtor"].lower(), row["debtor"].lower() or None),
                    row["creditor"],
                    row["type"],
                    row["incurred"],
                    low,
                    high,
                    row["amount"],
                )
            )
    return assets, debts, problems


def report_year(page):
    m = CALENDAR.search(text(page))
    return int(m.group(1)) if m else None


def norm(name):
    name = SUFFIX.sub("", (name or "").strip())
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z ]", "", name.lower().replace("-", " ")).strip()


def first_names(filing):
    names = [norm(filing["first_name"])]
    m = re.match(r"^[^,]+,\s*([^(]+)", filing.get("filer") or "")
    if m:
        names.append(norm(m.group(1)))
    return [n.split()[0] for n in names if n]


def match_senator(conn, filing):
    last = norm(filing["last_name"])
    rows = conn.execute(
        "SELECT DISTINCT m.bioguide_id, m.first_name, m.last_name FROM members m"
        " JOIN terms t ON t.bioguide_id = m.bioguide_id"
        " WHERE t.chamber = 'senate' AND t.end_date >= ?",
        (START,),
    ).fetchall()
    same = [r for r in rows if norm(r["last_name"]) == last or norm(r["last_name"]).split()[-1:] == last.split()[-1:]]
    same = [r for r in same if norm(r["last_name"]) == last] or same
    if len(same) > 1:
        firsts = first_names(filing)
        same = [
            r
            for r in same
            if any(
                f.startswith(norm(r["first_name"]).split()[0]) or norm(r["first_name"]).startswith(f) for f in firsts
            )
        ]
    return same[0]["bioguide_id"] if len(same) == 1 else None


def senator_state(conn, bioguide):
    row = conn.execute("SELECT state FROM members WHERE bioguide_id=?", (bioguide,)).fetchone() if bioguide else None
    return row[0] if row else None


def save_filing(conn, f):
    bioguide = match_senator(conn, f)
    year = int(f["filing_date"][:4]) if f["filing_date"] else date.today().year
    cur = conn.execute(
        "INSERT INTO ptr_filings (filing_id, year, chamber, first_name, last_name, state_district, bioguide_id,"
        " filing_date, status, source_url, title) VALUES (?, ?, 'senate', ?, ?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT(filing_id) DO UPDATE SET bioguide_id=COALESCE(excluded.bioguide_id, ptr_filings.bioguide_id)",
        (
            f["filing_id"],
            year,
            f["first_name"],
            f["last_name"],
            senator_state(conn, bioguide),
            bioguide,
            f["filing_date"],
            "paper" if f["kind"] == "paper" else "listed",
            f["url"],
            f["title"],
        ),
    )
    return cur.rowcount


def save_annual_filing(conn, f, year):
    bioguide = match_senator(conn, f)
    conn.execute(
        "INSERT INTO annual_filings (filing_id, report_year, report_type, first_name, last_name, state_district,"
        " bioguide_id, filing_date, status, source_url) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT(filing_id) DO UPDATE SET bioguide_id=COALESCE(excluded.bioguide_id, annual_filings.bioguide_id)",
        (
            f["filing_id"],
            year,
            "amendment" if "amendment" in f["title"].lower() else "annual",
            f["first_name"],
            f["last_name"],
            senator_state(conn, bioguide),
            bioguide,
            f["filing_date"],
            "paper" if f["kind"] == "paper" else "listed",
            f["url"],
        ),
    )


def save_trades(conn, filing_id, rows, filing_date):
    for t in rows:
        t["notified_date"] = t["notified_date"] or filing_date
    trades.save_trades(conn, filing_id, rows)


def next_start(conn):
    row = conn.execute("SELECT listed_through FROM senate_ptr_listing WHERE id=1").fetchone()
    newest = conn.execute("SELECT MAX(filing_date) FROM ptr_filings WHERE chamber='senate'").fetchone()[0]
    known = max(d for d in (row[0] if row else None, newest, START) if d)
    return max(START, (date.fromisoformat(known) - timedelta(days=OVERLAP_DAYS)).isoformat())


def mark_listed(conn, through):
    conn.execute(
        "INSERT INTO senate_ptr_listing (id, listed_through) VALUES (1, ?)"
        " ON CONFLICT(id) DO UPDATE SET listed_through=GREATEST(senate_ptr_listing.listed_through, excluded.listed_through)",
        (through,),
    )


def windows(start, today):
    day = date.fromisoformat(start)
    while day <= today:
        end = min(day + timedelta(days=WINDOW_DAYS - 1), today)
        yield day.isoformat(), end.isoformat()
        day = end + timedelta(days=1)


class Site:
    def __init__(self, conn, page, delay=DELAY):
        self.conn, self.page, self.delay, self.requests = conn, page, delay, 0

    def check(self, where):
        if CHALLENGE.search(self.page.content()[:5000]):
            record_block(self.conn, SOURCE, f"Akamai bot challenge on {where}")
            raise Blocked(f"{SOURCE}: Akamai bot challenge on {where}")

    def agree(self):
        self.check(self.page.url)
        box = self.page.locator("#agree_statement")
        if box.count():
            scraper.wait(self.delay)
            box.check()
            self.page.wait_for_url("**/search/", timeout=30000)
            self.page.wait_for_load_state("domcontentloaded")
        if not self.page.evaluate(TOKEN):
            raise IOError(f"{SOURCE}: no CSRF token after the agreement page")

    def open(self, url):
        scraper.wait(self.delay)
        self.requests += 1
        response = self.page.goto(url, wait_until="domcontentloaded")
        self.check(url)
        if self.page.locator("#agree_statement").count():
            self.agree()
            response = self.page.goto(url, wait_until="domcontentloaded")
            self.check(url)
        if response is None or response.status != 200:
            raise IOError(f"{SOURCE}: HTTP {response.status if response else 0} on {url}")
        return self.page.content()

    def search(self, types, start, end, offset):
        form = {
            "start": str(offset),
            "length": str(PAGE),
            "report_types": types,
            "filer_types": SENATORS,
            "submitted_start_date": datetime.fromisoformat(start).strftime("%m/%d/%Y 00:00:00"),
            "submitted_end_date": datetime.fromisoformat(end).strftime("%m/%d/%Y 23:59:59"),
            "candidate_state": "",
            "senator_state": "",
            "office_id": "",
            "first_name": "",
            "last_name": "",
        }
        for attempt in range(2):
            scraper.wait(self.delay)
            self.requests += 1
            token = self.page.evaluate(TOKEN)
            status, body = self.page.evaluate(SEARCH, [token, {**form, "csrfmiddlewaretoken": token or ""}])
            try:
                return json.loads(body)
            except ValueError:
                if attempt:
                    raise IOError(f"{SOURCE}: search answered HTTP {status}, not JSON: {body[:200]}") from None
                self.page.goto(HOME, wait_until="domcontentloaded")
                self.agree()

    def listing(self, types, start, end, deadline):
        offset = 0
        while time.time() < deadline:
            payload = self.search(types, start, end, offset)
            data = payload.get("data") or []
            yield from parse_search(payload)
            offset += len(data)
            total = payload.get("recordsFiltered", payload.get("recordsTotal"))
            if not data or total is None or offset >= int(total):
                return
        raise TimeoutError


def list_ptrs(conn, site, start, today, deadline):
    listed = 0
    for w_start, w_end in windows(start, today):
        try:
            for f in site.listing(PTR_REPORTS, w_start, w_end, deadline):
                save_filing(conn, f)
                listed += 1
        except TimeoutError:
            conn.commit()
            return listed, False
        mark_listed(conn, w_end)
        conn.commit()
    return listed, True


def read_ptrs(conn, site, deadline, budget):
    counts = {"parsed": 0, "no_trades": 0, "failed": 0}
    todo = conn.execute(
        "SELECT filing_id, source_url, filing_date FROM ptr_filings"
        " WHERE chamber='senate' AND status='listed' ORDER BY filing_date LIMIT ?",
        (budget,),
    ).fetchall()
    for row in todo:
        if time.time() >= deadline:
            break
        page = site.open(row["source_url"])
        archive(SOURCE, f"ptr_{row['filing_id']}", page)
        try:
            rows = parse_ptr(page)
            save_trades(conn, row["filing_id"], rows, filed_date(page) or row["filing_date"])
            counts["parsed"] += 1
            counts["no_trades"] += not rows
        except (ValueError, KeyError) as e:
            conn.execute(
                "UPDATE ptr_filings SET status='failed', error=? WHERE filing_id=?",
                (f"{type(e).__name__}: {e}"[:500], row["filing_id"]),
            )
            counts["failed"] += 1
        conn.commit()
    return counts


def list_annual(conn, site, years, today, deadline):
    listed = 0
    for year in years:
        start = date(year + 1, 1, 1)
        if start > today:
            continue
        end = min(date(year + 1, 12, 31), today)
        try:
            for f in site.listing(ANNUAL_REPORTS, start.isoformat(), end.isoformat(), deadline):
                save_annual_filing(conn, f, year)
                listed += 1
        except TimeoutError:
            break
        finally:
            conn.commit()
    return listed


def read_annual(conn, site, deadline, budget):
    counts = {"parsed": 0, "review": 0}
    todo = conn.execute(
        "SELECT filing_id, report_year, source_url FROM annual_filings"
        " WHERE status='listed' AND source_url ILIKE ? ORDER BY report_year DESC, filing_date DESC LIMIT ?",
        (BASE + "%", budget),
    ).fetchall()
    for row in todo:
        if time.time() >= deadline:
            break
        page = site.open(row["source_url"])
        archive(SOURCE, f"annual_{row['filing_id']}", page)
        try:
            assets, debts, problems = parse_annual(page)
        except ValueError as e:
            assets, debts, problems = [], [], [str(e)]
        covers = report_year(page)
        if covers and covers != row["report_year"]:
            problems.append(f"report covers {covers}, listing says {row['report_year']}")
        networth.save_report(conn, row["filing_id"], assets, debts, problems)
        counts["review" if problems else "parsed"] += 1
        conn.commit()
    return counts


def enabled():
    return setting("SENATE_EFD_AGREE") == "1"


def sync(conn, deadline, ptrs=True, annual_years=(), budget=150, today=None, delay=DELAY, browse=None):
    if not enabled():
        return {"skipped": "SENATE_EFD_AGREE is not 1 (collector/.env); Senate eFD not contacted"}
    until = paused_until(conn, SOURCE)
    if until:
        return {"skipped": f"{SOURCE} paused until {until}"}
    today = today or date.today()

    def run(page):
        site = Site(conn, page, delay)
        site.agree()
        result = {}
        if ptrs:
            start = next_start(conn)
            listed, complete = list_ptrs(conn, site, start, today, deadline)
            result["trades"] = {"since": start, "listed": listed, "listing_complete": complete}
            result["trades"] |= read_ptrs(conn, site, deadline, budget)
        if annual_years:
            result["annual"] = {"listed": list_annual(conn, site, annual_years, today, deadline)}
            result["annual"] |= read_annual(conn, site, deadline, budget)
        result["requests"] = site.requests
        return result

    try:
        result = (browse or scraper.browse)(HOME, run, profile=PROFILE, timeout=120)
    finally:
        if browse is None:
            scraper.close()
    record_success(conn, SOURCE)
    conn.commit()
    return result
