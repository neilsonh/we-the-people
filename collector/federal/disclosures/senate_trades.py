import json
import re
from datetime import date, datetime, timezone

from core.fetch import fetch
from federal.disclosures import trades
from federal.disclosures.endpoints import SENATE_PTR_DATASET

SOURCE = "github-senate-ptr"
START = "2023-01-01"
STALE_DAYS = 3

TYPES = {
    "purchase": "purchase",
    "sale (full)": "sale",
    "sale": "sale",
    "sale (partial)": "sale_partial",
    "exchange": "exchange",
}
OWNERS = {"self": None, "spouse": "SP", "joint": "JT", "child": "DC", "dependent child": "DC"}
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
    "other": "OT",
    "commodities/futures contract": "OT",
    "cryptocurrency": "CT",
    "non-public stock": "OT",
}
TICKER_PREFIX = re.compile(r"^([A-Z][A-Z.]{0,5})\s+-\s+")
SUFFIX = re.compile(r",?\s+(jr|sr|ii|iii|iv)\.?$", re.I)


def clean(value):
    return " ".join((value or "").split())


def parse_trade(t, filing_date):
    asset = clean(t.get("asset"))
    ticker = clean(t.get("ticker")) or None
    if not ticker:
        m = TICKER_PREFIX.match(asset)
        ticker = m.group(1) if m else None
    kind = clean(t.get("type")).lower()
    owner = clean(t.get("owner")).lower()
    a_type = clean(t.get("asset_type"))
    low, high = t.get("lo"), t.get("hi")
    return {
        "owner": OWNERS.get(owner, owner.upper() or None),
        "asset": asset,
        "asset_type": ASSET_TYPES.get(a_type.lower(), a_type or None),
        "ticker": ticker,
        "transaction_type": TYPES.get(kind, kind or "unknown"),
        "trade_date": t.get("date"),
        "notified_date": filing_date,
        "amount_min": int(low) if low is not None else None,
        "amount_max": int(high) if high is not None and high != low else None,
    }


def parse_report(r):
    filing = {
        "filing_id": r["id"],
        "first_name": clean(r.get("first")),
        "last_name": clean(r.get("last")),
        "filing_date": r.get("filed"),
        "url": r["url"],
        "title": clean(r.get("title")) or None,
        "kind": "paper" if "/paper/" in r["url"] else "ptr",
    }
    return filing, [parse_trade(t, filing["filing_date"]) for t in r.get("trades") or []]


def norm(name):
    name = SUFFIX.sub("", (name or "").strip())
    return re.sub(r"[^a-z ]", "", name.lower().replace("-", " ")).strip()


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
        firsts = [n.split()[0] for n in [norm(filing["first_name"])] if n]
        same = [
            r
            for r in same
            if any(
                f.startswith(norm(r["first_name"]).split()[0]) or norm(r["first_name"]).startswith(f) for f in firsts
            )
        ]
    return same[0]["bioguide_id"] if len(same) == 1 else None


def save_filing(conn, f):
    bioguide = match_senator(conn, f)
    state = conn.execute("SELECT state FROM members WHERE bioguide_id=?", (bioguide,)).fetchone() if bioguide else None
    year = int(f["filing_date"][:4]) if f["filing_date"] else date.today().year
    conn.execute(
        "INSERT INTO ptr_filings (filing_id, year, chamber, first_name, last_name, state_district, bioguide_id,"
        " filing_date, status, source_url, title, parser) VALUES (?, ?, 'senate', ?, ?, ?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT(filing_id) DO UPDATE SET bioguide_id=COALESCE(excluded.bioguide_id, ptr_filings.bioguide_id),"
        " title=excluded.title, parser=excluded.parser",
        (
            f["filing_id"],
            year,
            f["first_name"],
            f["last_name"],
            state[0] if state else None,
            bioguide,
            f["filing_date"],
            "paper" if f["kind"] == "paper" else "listed",
            f["url"],
            f["title"],
            trades.PARSER,
        ),
    )
    return bioguide


def sync(conn, today=None):
    data = json.loads(fetch(conn, SOURCE, SENATE_PTR_DATASET))
    done = {
        r[0]
        for r in conn.execute(
            "SELECT filing_id FROM ptr_filings WHERE chamber='senate' AND parser = ?"
            " AND status IN ('parsed', 'no_trades_found', 'paper')",
            (trades.PARSER,),
        )
    }
    added = paper = trade_rows = unmatched = 0
    for report in data.get("reports") or []:
        if report.get("id") in done:
            continue
        filing, rows = parse_report(report)
        unmatched += save_filing(conn, filing) is None
        if filing["kind"] == "paper":
            paper += 1
        else:
            trades.save_trades(conn, filing["filing_id"], rows)
            trade_rows += len(rows)
        added += 1
    conn.commit()
    updated = data.get("updated")
    result = {"new_reports": added, "paper": paper, "trades": trade_rows, "unmatched_senators": unmatched}
    result["dataset_updated"] = updated
    if updated:
        days = ((today or datetime.now(timezone.utc).date()) - datetime.fromisoformat(updated).date()).days
        if days > STALE_DAYS:
            result["warning"] = f"senate-ptr not updated for {days} days"
    return result
