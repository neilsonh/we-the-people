import time
from collections import Counter
from datetime import date

from core.fetch import Blocked, fetch
from core.settings import DATA
from federal.disclosures import amendments, networth, networth_scans, prices, scans, senate_efd, senate_trades, trades
from federal.disclosures import endpoints as ep
from house_disclosures import parse

SOURCES = {"disclosures": "disclosures-clerk.house.gov"}


def sync_trades(conn, years, deadline, budget=300):
    listed = 0
    for year in years:
        index = fetch(
            conn, SOURCES["disclosures"], ep.HOUSE_DISCLOSURE_INDEX.format(year=year), raw=True, missing_ok=True
        )
        if index is None:
            continue
        for filing in trades.parse_index(index, year):
            trades.save_filing(conn, filing)
            listed += 1
        conn.commit()
    conn.execute(
        "UPDATE stock_trades SET bioguide_id = (SELECT f.bioguide_id FROM ptr_filings f"
        " WHERE f.filing_id = stock_trades.filing_id) WHERE bioguide_id IS NULL"
    )
    conn.commit()
    done = Counter()
    todo = conn.execute(
        "SELECT filing_id, year, source_url, status FROM ptr_filings WHERE chamber = 'house' AND read_by IS NULL"
        " AND (status = 'listed' OR (status IN ('parsed', 'no_trades_found', 'failed') AND parser IS DISTINCT FROM ?))"
        " ORDER BY status = 'listed' DESC, filing_date DESC",
        (trades.PARSER,),
    ).fetchall()
    for row in todo:
        path = DATA / "raw" / "ptr" / str(row["year"]) / f"{row['filing_id']}.pdf"
        if time.time() >= deadline or (not path.exists() and budget <= 0):
            done["left"] += 1
            continue
        if not path.exists():
            budget -= 1
            pdf = fetch(conn, SOURCES["disclosures"], row["source_url"], raw=True, missing_ok=True)
            if pdf is None:
                if row["status"] == "listed":
                    conn.execute("UPDATE ptr_filings SET status='missing' WHERE filing_id=?", (row["filing_id"],))
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(pdf)
        try:
            filing = parse(path)
            if filing.kind == "paper":
                conn.execute("UPDATE ptr_filings SET status='paper' WHERE filing_id=?", (row["filing_id"],))
                done["paper"] += 1
            else:
                trades.save_trades(conn, row["filing_id"], *trades.from_filing(filing))
                done["parsed"] += 1
        except Exception as e:
            conn.rollback()
            conn.execute(
                "UPDATE ptr_filings SET status='failed', error=?, parser=? WHERE filing_id=?",
                (f"{type(e).__name__}: {e}"[:500], trades.PARSER, row["filing_id"]),
            )
            done["failed"] += 1
        conn.commit()
    return {"filings_listed": listed, "parsed": 0, "failed": 0, **done}


def report_years():
    year = date.today().year
    return (year - 2, year - 1)


def trades_job(conn, deadline, budget):
    result = {}
    year = date.today().year
    try:
        result["house"] = sync_trades(conn, (year - 1, year), deadline, budget)
    except Blocked as e:
        result["house"] = {"blocked": str(e)}
    try:
        result["senate"] = senate_trades.sync(conn)
    except (Blocked, IOError, ValueError) as e:
        result["senate"] = {"blocked": str(e)}
    if "blocked" in result["senate"] or "warning" in result["senate"]:
        result["senate_backup"] = senate_backup(conn, deadline, budget)
    if (
        "blocked" in result["house"]
        and "blocked" in result["senate"]
        and "trades" not in result.get("senate_backup", {})
    ):
        raise Blocked(f"both trade sources blocked: {result}")
    return {**result, "corrected": amendments.update(conn)}


def latest_trades_job(conn, deadline, budget):
    result = {}
    sources = {
        "house": lambda: sync_trades(conn, (date.today().year,), deadline, budget),
        "senate": lambda: senate_trades.sync(conn),
    }
    for name, sync in sources.items():
        try:
            result[name] = sync()
        except (Blocked, IOError, ValueError) as e:
            conn.rollback()
            result[name] = {"blocked": str(e)}
    if all("blocked" in part for part in result.values()):
        raise Blocked(f"both trade sources blocked: {result}")
    return {**result, "corrected": amendments.update(conn)}


def senate_backup(conn, deadline, budget):
    try:
        return senate_efd.sync(conn, deadline, ptrs=True, budget=budget)
    except Blocked as e:
        return {"blocked": str(e)}
    except Exception as e:
        conn.rollback()
        return {"failed": f"{type(e).__name__}: {e}"}


def scans_job(conn, deadline, budget, recheck=False):
    result = scans.sync(conn, deadline, budget, recheck)
    amendments.update(conn)
    return result


def prices_job(conn, deadline, budget):
    return prices.sync(conn, deadline, budget)


def networth_job(conn, deadline, budget):
    return networth.sync(conn, report_years(), deadline, budget)


def senate_efd_job(conn, deadline, budget, trades_too=False):
    return senate_efd.sync(conn, deadline, ptrs=trades_too, annual_years=report_years(), budget=budget)


def networth_scans_job(conn, deadline, budget, recheck=False):
    return networth_scans.sync(conn, deadline, budget, recheck)
