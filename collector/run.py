import argparse
import fcntl
import sys
import time
from datetime import date, timedelta

import amendments
import backup
import bill_text
import checks
import floor
import meetings
import networth
import networth_scans
import nominations
import prices
import record
import reports
import scans
import senate_efd
import senate_trades
import sync
import votes
from congress_api import api_key
from db import DATA, connect, now
from fetch import Blocked

BILL_BUDGET = 4000
WHY_BUDGET = 2000
WHY_MINUTES = 45
HEARING_MINUTES = 30
PRICE_BUDGET = 600
ANNUAL_BUDGET = 150
SCAN_BUDGET = 150


def main(argv=None):
    ap = argparse.ArgumentParser(prog="run.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("daily")
    d.add_argument("--minutes", type=int, default=240)
    d.add_argument("--bills", type=int, default=BILL_BUDGET)
    sub.add_parser("members")
    sub.add_parser("floor")
    b = sub.add_parser("bills")
    b.add_argument("--minutes", type=int, default=240)
    b.add_argument("--budget", type=int, default=BILL_BUDGET)
    tr = sub.add_parser("trades")
    tr.add_argument("--minutes", type=int, default=120)
    tr.add_argument("--budget", type=int, default=1000, help="House PDFs to parse")
    pr = sub.add_parser("prices", help="stock prices and trade scores (Yahoo Finance)")
    pr.add_argument("--minutes", type=int, default=60)
    pr.add_argument("--budget", type=int, default=PRICE_BUDGET, help="tickers to download")
    nw = sub.add_parser("networth", help="House annual financial disclosures")
    nw.add_argument("--minutes", type=int, default=120)
    nw.add_argument("--budget", type=int, default=1000, help="PDFs to read")
    se = sub.add_parser("senate-efd", help="Senate eFD in Chrome: trade reports and annual reports")
    se.add_argument("--minutes", type=int, default=60)
    se.add_argument("--budget", type=int, default=ANNUAL_BUDGET, help="report pages to open")
    se.add_argument("--no-trades", action="store_true", help="annual reports only")
    sc = sub.add_parser("scans", help="read House trade reports filed on paper (OpenRouter, paid)")
    sc.add_argument("--minutes", type=int, default=120)
    sc.add_argument("--budget", type=int, default=SCAN_BUDGET, help="pages to send to the model")
    ns = sub.add_parser("networth-scans", help="read House annual reports filed on paper (OpenRouter, paid)")
    ns.add_argument("--minutes", type=int, default=120)
    ns.add_argument("--budget", type=int, default=SCAN_BUDGET, help="pages to send to the model")
    v = sub.add_parser("votes")
    v.add_argument("--minutes", type=int, default=120)
    v.add_argument(
        "--senate-max",
        type=int,
        default=sync.SENATE_PER_RUN,
        help="most Senate votes to fetch this run (default %(default)s)",
    )
    im = sub.add_parser("import-votes", help="load archived roll-call XML (data/raw/...) without fetching")
    im.add_argument("folder")
    w = sub.add_parser("why", help="why each bill exists: findings, committee reports, sponsor statements")
    w.add_argument("--minutes", type=int, default=45)
    sub.add_parser("import-bills", help="reload bills from archived BILLSTATUS files without fetching")
    hr = sub.add_parser("hearings", help="committee hearings and markups: witnesses, documents, related bills")
    hr.add_argument("--minutes", type=int, default=30)
    sub.add_parser("backup", help="save a Postgres dump to the data folder's backups, keeping the last 7")
    sub.add_parser("status")
    args = ap.parse_args(argv)
    conn = connect()
    if args.cmd == "status":
        import report

        report.status(conn)
        checks.report(conn, print)
        return 0
    if args.cmd == "members":
        return job(conn, "members", lambda: sync.sync_members(conn, with_history=True))
    if args.cmd == "floor":
        return job(conn, "floor", lambda: floor_job(conn))
    if args.cmd == "hearings":
        return job(conn, "hearings", lambda: hearings_job(conn, time.time() + args.minutes * 60))
    if args.cmd == "backup":
        return job(conn, "backup", backup.run)
    if args.cmd == "why":
        return job(conn, "why", lambda: why_job(conn, time.time() + args.minutes * 60))
    if args.cmd == "import-bills":
        return job(conn, "import-bills", lambda: sync.import_archived_bills(conn, DATA / "raw" / "govinfo.gov"))
    if args.cmd == "bills":
        deadline = time.time() + args.minutes * 60
        return job(conn, "bills", lambda: bills_job(conn, deadline, args.budget))
    if args.cmd == "trades":
        deadline = time.time() + args.minutes * 60
        return job(conn, "trades", lambda: trades_job(conn, deadline, args.budget))
    if args.cmd == "prices":
        deadline = time.time() + args.minutes * 60
        return job(conn, "prices", lambda: prices.sync(conn, deadline, args.budget))
    if args.cmd == "networth":
        deadline = time.time() + args.minutes * 60
        return job(conn, "networth", lambda: networth.sync(conn, report_years(), deadline, args.budget))
    if args.cmd == "senate-efd":
        deadline = time.time() + args.minutes * 60
        return job(
            conn,
            "senate-efd",
            lambda: senate_efd.sync(
                conn, deadline, ptrs=not args.no_trades, annual_years=report_years(), budget=args.budget
            ),
        )
    if args.cmd == "scans":
        deadline = time.time() + args.minutes * 60
        return job(conn, "scans", lambda: scans_job(conn, deadline, args.budget))
    if args.cmd == "networth-scans":
        deadline = time.time() + args.minutes * 60
        return job(conn, "networth-scans", lambda: networth_scans.sync(conn, deadline, args.budget))
    if args.cmd == "votes":
        deadline = time.time() + args.minutes * 60
        return job(conn, "votes", lambda: sync.sync_votes(conn, deadline, senate_max=args.senate_max))
    if args.cmd == "import-votes":
        return job(conn, "votes", lambda: sync.import_archived(conn, args.folder))
    return daily(conn, args.minutes, args.bills)


def daily(conn, minutes, bill_budget):
    deadline = time.time() + minutes * 60
    first_run = conn.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0
    status = job(
        conn, "members", lambda: sync.sync_members(conn, with_history=first_run or date.today().weekday() == 6)
    )
    status |= job(conn, "votes", lambda: sync.sync_votes(conn, deadline))
    status |= job(conn, "floor", lambda: floor_job(conn))
    status |= job(conn, "trades", lambda: trades_job(conn, time.time() + 1800, 300))
    status |= job(conn, "scans", lambda: scans_job(conn, time.time() + 1800, SCAN_BUDGET))
    status |= job(conn, "prices", lambda: prices.sync(conn, time.time() + 1800, PRICE_BUDGET))
    status |= job(conn, "networth", lambda: networth.sync(conn, report_years(), time.time() + 1200, ANNUAL_BUDGET))
    status |= job(
        conn,
        "senate-efd",
        lambda: senate_efd.sync(
            conn, time.time() + 1200, ptrs=False, annual_years=report_years(), budget=ANNUAL_BUDGET
        ),
    )
    status |= job(conn, "networth-scans", lambda: networth_scans.sync(conn, time.time() + 1800, SCAN_BUDGET))
    status |= job(conn, "bills", lambda: bills_job(conn, deadline, bill_budget))
    status |= job(conn, "hearings", lambda: hearings_job(conn, min(deadline, time.time() + HEARING_MINUTES * 60)))
    status |= job(conn, "why", lambda: why_job(conn, min(deadline, time.time() + WHY_MINUTES * 60)))
    status |= job(conn, "backup", backup.run)
    checks.report(conn, lambda line: print(f"[{now()}] {line}", flush=True))
    return status


def hearings_job(conn, deadline):
    key = api_key()
    if not key:
        return {"skipped": "no CONGRESS_API_KEY"}
    return meetings.sync(conn, key, votes.congress_for_year(date.today().year), deadline, time.time)


def why_job(conn, deadline):
    parts = {
        "reports": lambda until: reports.sync(conn, until, WHY_BUDGET, time.time),
        "bill_text": lambda until: bill_text.sync(conn, until, WHY_BUDGET, time.time),
    }
    key = api_key()
    if key:
        parts = {"statements": lambda until: record.sync(conn, key, until, WHY_BUDGET, time.time)} | parts
    result = {}
    for i, (name, part) in enumerate(parts.items()):
        share = time.time() + (deadline - time.time()) / (len(parts) - i)
        try:
            result[name] = part(share)
        except (Blocked, IOError, ValueError) as e:
            conn.rollback()
            result[name] = {"blocked" if isinstance(e, Blocked) else "failed": str(e)[:200]}
    return result


def floor_job(conn):
    parts = {
        "house": lambda: floor.sync_house(conn),
        "senate_sessions": lambda: floor.sync_senate_sessions(conn),
        "nominations_on_calendar": lambda: nominations.sync_calendar(conn),
    }
    key = api_key()
    if key:
        parts["nominations"] = lambda: nominations.sync_status(conn, key, votes.congress_for_year(date.today().year))
    result = {}
    for name, part in parts.items():
        try:
            result[name] = part()
        except (Blocked, IOError, ValueError, SyntaxError) as e:
            conn.rollback()
            result[name] = {"blocked" if isinstance(e, Blocked) else "failed": str(e)[:200]}
    if all(isinstance(v, dict) and ("blocked" in v or "failed" in v) for v in result.values()):
        raise Blocked(f"every floor source failed: {result}")
    return result


def report_years():
    year = date.today().year
    return (year - 2, year - 1)


def trades_job(conn, deadline, budget):
    result = {}
    year = date.today().year
    try:
        result["house"] = sync.sync_trades(conn, (year - 1, year), deadline, budget)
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


def senate_backup(conn, deadline, budget):
    try:
        return senate_efd.sync(conn, deadline, ptrs=True, budget=budget)
    except Blocked as e:
        return {"blocked": str(e)}
    except Exception as e:
        conn.rollback()
        return {"failed": f"{type(e).__name__}: {e}"}


def scans_job(conn, deadline, budget):
    result = scans.sync(conn, deadline, budget)
    amendments.update(conn)
    return result


def bills_job(conn, deadline, budget, today=None):
    today = today or date.today()
    congress = votes.congress_for_year(today.year)
    result, notes, api_ok = {}, [], False
    empty = conn.execute("SELECT COUNT(*) FROM bill_files").fetchone()[0] == 0
    key = api_key()
    if key:
        since = sync.last_api_sync(conn) or f"{(today - timedelta(days=2)).isoformat()}T00:00:00Z"
        try:
            result["api"] = sync.queue_from_api(conn, congress, since, key)
            api_ok = True
            notes.append("api ok")
        except (IOError, Blocked, ValueError, KeyError) as e:
            notes.append(f"api failed, fell back to govinfo listing: {e}")
    else:
        notes.append("no CONGRESS_API_KEY, using govinfo listing")
    if not api_ok or empty or today.weekday() == 6:
        result["govinfo_queued"] = sync.queue_from_govinfo(conn, congress)
    result |= sync.fetch_queued(conn, deadline, budget)
    result["note"] = "; ".join(notes)
    return result


def job(conn, name, fn):
    with open(DATA / f"{name}.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log(f"{name}: already running elsewhere; skipped")
            return 0
        return locked_job(conn, name, fn)


def locked_job(conn, name, fn):
    conn.execute(
        "UPDATE crawl_runs SET status='interrupted', finished_at=COALESCE(finished_at, started_at)"
        " WHERE job=? AND status='running'",
        (name,),
    )
    run_id = conn.execute(
        "INSERT INTO crawl_runs (job, started_at) VALUES (?, ?) RETURNING id", (name, now())
    ).fetchone()[0]
    conn.commit()
    try:
        result = fn()
        conn.execute(
            "UPDATE crawl_runs SET finished_at=?, status='complete', note=? WHERE id=?",
            (now(), str(result)[:1000], run_id),
        )
        conn.commit()
        log(f"{name}: {result}")
        return 0
    except Blocked as e:
        conn.rollback()
        conn.execute(
            "UPDATE crawl_runs SET finished_at=?, status='blocked', note=? WHERE id=?", (now(), str(e), run_id)
        )
        conn.commit()
        log(f"{name}: blocked, source paused: {e}")
        return 1
    except Exception as e:
        conn.rollback()
        conn.execute(
            "UPDATE crawl_runs SET finished_at=?, status='failed', note=? WHERE id=?",
            (now(), f"{type(e).__name__}: {e}"[:1000], run_id),
        )
        conn.commit()
        log(f"{name}: failed: {type(e).__name__}: {e}")
        return 1


def log(msg):
    print(f"[{now()}] {msg}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
