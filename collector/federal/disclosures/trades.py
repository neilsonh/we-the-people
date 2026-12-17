import io
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timedelta

from federal.disclosures.endpoints import HOUSE_PTR_PDF as PTR_PDF

PARSER = 1
OWNERS = {"spouse": "SP", "joint": "JT", "dependent": "DC"}
TICKER_TYPES = {"ST", "OP", "EF", "ET", "OT", "RS"}
OLDEST = timedelta(days=3 * 365)


def parse_index(zip_bytes, year):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".xml"))
        root = ET.fromstring(zf.read(name).decode("utf-8-sig"))
    out = []
    for m in root.iter("Member"):
        if (m.findtext("FilingType") or "").strip() != "P":
            continue
        doc = (m.findtext("DocID") or "").strip()
        filed = (m.findtext("FilingDate") or "").strip()
        out.append(
            {
                "filing_id": doc,
                "year": year,
                "first_name": (m.findtext("First") or "").strip(),
                "last_name": (m.findtext("Last") or "").strip(),
                "state_district": (m.findtext("StateDst") or "").strip(),
                "filing_date": datetime.strptime(filed, "%m/%d/%Y").date().isoformat() if filed else None,
                "source_url": PTR_PDF.format(year=year, doc_id=doc),
                "electronic": doc.startswith("2"),
            }
        )
    return out


def from_filing(filing):
    if filing.kind != "ptr":
        raise ValueError(f"expected a transaction report, got {filing.kind}")
    rows = [
        {
            "owner": OWNERS.get(t.owner),
            "asset": t.asset,
            "asset_type": t.asset_type,
            "ticker": t.ticker if t.asset_type in TICKER_TYPES else None,
            "transaction_type": t.transaction_type,
            "trade_date": t.trade_date,
            "notified_date": t.notification_date,
            "amount_min": t.amount_min,
            "amount_max": t.amount_max,
            "change": t.filing_status if t.filing_status in ("Amended", "Deleted") else None,
        }
        for t in filing.trades
        if t.asset and t.transaction_type
    ]
    problem = None
    if filing.expected_rows is not None and len(rows) != filing.expected_rows:
        problem = f"read {len(rows)} of {filing.expected_rows} rows"
    return rows, problem


def check_dates(trade, filed):
    traded, notified = trade["trade_date"], trade["notified_date"]
    if filed and traded and not plausible(traded, filed):
        traded = None
    if notified and ((filed and notified > filed) or (traded and notified < traded)):
        notified = None
    blanked = (traded != trade["trade_date"]) + (notified != trade["notified_date"])
    trade["trade_date"], trade["notified_date"] = traded, notified
    return blanked


def plausible(traded, filed):
    return (date.fromisoformat(filed) - OLDEST).isoformat() <= traded <= filed


def match_member(conn, filing):
    sd = filing["state_district"]
    state, district = sd[:2], int(sd[2:]) if sd[2:].isdigit() else None
    rows = conn.execute(
        "SELECT bioguide_id, first_name FROM members WHERE lower(last_name)=lower(?) AND state=?",
        (filing["last_name"], state),
    ).fetchall()
    if len(rows) > 1 and district is not None:
        rows = conn.execute(
            "SELECT bioguide_id, first_name FROM members WHERE lower(last_name)=lower(?) AND state=? AND district=?",
            (filing["last_name"], state, district),
        ).fetchall()
    return rows[0]["bioguide_id"] if len(rows) == 1 else match_seat(conn, filing, state, district)


def name_words(*names):
    text = unicodedata.normalize("NFKD", " ".join(n or "" for n in names))
    return {w for w in re.findall(r"[a-z]+", text.encode("ascii", "ignore").decode().lower()) if len(w) > 1}


def match_seat(conn, filing, state, district):
    if district is None:
        return None
    filer = name_words(filing["first_name"], filing["last_name"])
    rows = conn.execute(
        "SELECT DISTINCT m.bioguide_id, m.first_name, m.last_name FROM members m JOIN terms t USING (bioguide_id)"
        " WHERE t.chamber = 'house' AND t.state = ? AND t.district = ?",
        (state, district),
    ).fetchall()
    found = [r["bioguide_id"] for r in rows if len(filer & name_words(r["first_name"], r["last_name"])) >= 2]
    return found[0] if len(found) == 1 else None


def save_filing(conn, filing):
    conn.execute(
        "INSERT INTO ptr_filings (filing_id, year, first_name, last_name, state_district, bioguide_id,"
        " filing_date, status, source_url) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT(filing_id) DO UPDATE SET bioguide_id=COALESCE(excluded.bioguide_id, ptr_filings.bioguide_id)",
        (
            filing["filing_id"],
            filing["year"],
            filing["first_name"],
            filing["last_name"],
            filing["state_district"],
            match_member(conn, filing),
            filing["filing_date"],
            "listed" if filing["electronic"] else "paper",
            filing["source_url"],
        ),
    )


def save_trades(conn, filing_id, trades, problem=None):
    bioguide, filed = conn.execute(
        "SELECT bioguide_id, filing_date FROM ptr_filings WHERE filing_id=?", (filing_id,)
    ).fetchone()
    trades = [dict(t) for t in trades]
    blanked = sum(check_dates(t, filed) for t in trades)
    notes = [n for n in (problem, f"{blanked} impossible dates left blank" if blanked else None) if n]
    conn.execute("DELETE FROM stock_trades WHERE filing_id=?", (filing_id,))
    conn.executemany(
        "INSERT INTO stock_trades (filing_id, seq, bioguide_id, owner, asset, asset_type, ticker,"
        " transaction_type, trade_date, notified_date, amount_min, amount_max, change)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                filing_id,
                i,
                bioguide,
                t["owner"],
                t["asset"],
                t["asset_type"],
                t["ticker"],
                t["transaction_type"],
                t["trade_date"],
                t["notified_date"],
                t["amount_min"],
                t["amount_max"],
                t.get("change"),
            )
            for i, t in enumerate(trades)
        ],
    )
    conn.execute(
        "UPDATE ptr_filings SET status=?, trades=?, error=?, parser=? WHERE filing_id=?",
        ("parsed" if trades else "no_trades_found", len(trades), "; ".join(notes) or None, PARSER, filing_id),
    )
