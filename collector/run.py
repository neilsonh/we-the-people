import argparse
import sys
import time

import federal.bills.jobs
import federal.campaigns.jobs
import federal.disclosures.jobs
import federal.districts.jobs
import federal.floor.jobs
import federal.hearings.jobs
import federal.lobbying.jobs
import federal.members.jobs
import federal.rules.jobs
import federal.votes.jobs
import federal.why.jobs
import people.jobs
import state.bills.jobs
import state.districts.jobs
import state.people.jobs
from core import backup
from core.db import WEB_READER, connect, grant_reader, now
from core.jobs import job
from core.settings import DATA, env_file
from health import checks, report

BILL_BUDGET = 4000
WHY_MINUTES = 45
HEARING_MINUTES = 30
LOBBYING_MINUTES = 30
STATE_BILL_MINUTES = 60
DESCRIPTION_MINUTES = 30
PRICE_BUDGET = 600
ANNUAL_BUDGET = 150
SCAN_BUDGET = 150
LATEST_TRADE_BUDGET = 60


def main(argv=None):
    ap = argparse.ArgumentParser(prog="run.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("daily")
    d.add_argument("--minutes", type=int, default=240)
    d.add_argument("--bills", type=int, default=BILL_BUDGET)
    n = sub.add_parser("now", help="today's votes, floor schedule and new trade reports only")
    n.add_argument("--minutes", type=int, default=20)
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
    sc.add_argument("--recheck", action="store_true", help="also reread reports only one model has read")
    ns = sub.add_parser("networth-scans", help="read House annual reports filed on paper (OpenRouter, paid)")
    ns.add_argument("--minutes", type=int, default=120)
    ns.add_argument("--budget", type=int, default=SCAN_BUDGET, help="pages to send to the model")
    ns.add_argument("--recheck", action="store_true", help="also reread reports only one model has read")
    v = sub.add_parser("votes")
    v.add_argument("--minutes", type=int, default=120)
    v.add_argument(
        "--senate-max",
        type=int,
        default=federal.votes.jobs.SENATE_PER_RUN,
        help="most Senate votes to fetch this run (default %(default)s)",
    )
    im = sub.add_parser("import-votes", help="load archived roll-call XML (data/raw/...) without fetching")
    im.add_argument("folder")
    w = sub.add_parser("why", help="why each bill exists: findings, committee reports, sponsor statements")
    w.add_argument("--minutes", type=int, default=45)
    sub.add_parser("import-bills", help="reload bills from archived BILLSTATUS files without fetching")
    hr = sub.add_parser("hearings", help="committee hearings and markups: witnesses, documents, related bills")
    hr.add_argument("--minutes", type=int, default=30)
    lb = sub.add_parser("lobbying", help="lobbying filings and lobbyist donations (lda.gov)")
    lb.add_argument("--minutes", type=int, default=30)
    sub.add_parser("campaigns", help="campaign money from FEC bulk files: totals, PACs, PAC gifts to candidates")
    sub.add_parser("districts", help="Census facts for every House district and state (ACS 5-year profile)")
    fr = sub.add_parser(
        "federal-rules", help="proposed rules, final rules and presidential documents (Federal Register)"
    )
    fr.add_argument("--backfill", action="store_true", help="load everything from 2025-01-01, not just recent days")
    sub.add_parser("states", help="every sitting state legislator in all 50 states, DC and Puerto Rico (Open States)")
    sb = sub.add_parser("state-bills", help="state bills, sponsors, actions and votes (Open States session files)")
    sb.add_argument("--minutes", type=int, default=240)
    de = sub.add_parser(
        "state-descriptions", help="what each Utah bill does, in the bill's own words (Utah Legislature)"
    )
    de.add_argument("--minutes", type=int, default=480)
    sub.add_parser("state-districts", help="state senate and house district outlines (Census TIGERweb)")
    sub.add_parser("people", help="give everyone one permanent ID across Congress and the states, from IDs they share")
    m = sub.add_parser(
        "merge-people", help="merge two permanent IDs found to be the same person; the old one keeps resolving"
    )
    m.add_argument("old")
    m.add_argument("new")
    sub.add_parser("district-shapes", help="outlines of every House district for each Congress (Census TIGERweb)")
    sub.add_parser("web-login", help="create or update the read-only database login the website uses")
    sub.add_parser("backup", help="save a Postgres dump to the data folder's backups, keeping the last 7")
    sub.add_parser("status")
    args = ap.parse_args(argv)
    conn = connect()
    if args.cmd == "status":
        report.status(conn)
        checks.report(conn, print)
        return 0
    if args.cmd == "now":
        return latest(conn, args.minutes)
    if args.cmd == "members":
        return job(conn, "members", lambda: federal.members.jobs.sync_members(conn, with_history=True))
    if args.cmd == "floor":
        return job(conn, "floor", lambda: federal.floor.jobs.floor_job(conn))
    if args.cmd == "hearings":
        return job(conn, "hearings", lambda: federal.hearings.jobs.hearings_job(conn, time.time() + args.minutes * 60))
    if args.cmd == "lobbying":
        return job(conn, "lobbying", lambda: federal.lobbying.jobs.lobbying_job(conn, time.time() + args.minutes * 60))
    if args.cmd == "campaigns":
        return job(conn, "campaigns", lambda: federal.campaigns.jobs.campaigns_job(conn))
    if args.cmd == "districts":
        return job(conn, "districts", lambda: federal.districts.jobs.districts_job(conn))
    if args.cmd == "federal-rules":
        return job(conn, "federal-rules", lambda: federal.rules.jobs.federal_rules_job(conn, backfill=args.backfill))
    if args.cmd == "states":
        return job(conn, "states", lambda: state.people.jobs.states_job(conn))
    if args.cmd == "state-bills":
        return job(conn, "state-bills", lambda: state.bills.jobs.state_bills_job(conn, time.time() + args.minutes * 60))
    if args.cmd == "state-descriptions":
        return job(
            conn,
            "state-descriptions",
            lambda: state.bills.jobs.descriptions_job(conn, time.time() + args.minutes * 60),
        )
    if args.cmd == "state-districts":
        return job(conn, "state-districts", lambda: state.districts.jobs.state_districts_job(conn))
    if args.cmd == "people":
        return job(conn, "people", lambda: people.jobs.people_job(conn))
    if args.cmd == "merge-people":
        return job(conn, "people", lambda: people.jobs.merge_job(conn, args.old, args.new))
    if args.cmd == "district-shapes":
        return job(conn, "district-shapes", lambda: federal.districts.jobs.shapes_job(conn))
    if args.cmd == "web-login":
        password = env_file().get("WEB_DB_PASSWORD")
        if not password:
            print("set WEB_DB_PASSWORD in the root .env first")
            return 1
        grant_reader(conn.pg, WEB_READER, password)
        print(f"{WEB_READER} can read every table and view, and nothing else")
        return 0
    if args.cmd == "backup":
        return job(conn, "backup", backup.run)
    if args.cmd == "why":
        return job(conn, "why", lambda: federal.why.jobs.why_job(conn, time.time() + args.minutes * 60))
    if args.cmd == "import-bills":
        return job(
            conn, "import-bills", lambda: federal.bills.jobs.import_archived_bills(conn, DATA / "raw" / "govinfo.gov")
        )
    if args.cmd == "bills":
        deadline = time.time() + args.minutes * 60
        return job(conn, "bills", lambda: federal.bills.jobs.bills_job(conn, deadline, args.budget))
    if args.cmd == "trades":
        deadline = time.time() + args.minutes * 60
        return job(conn, "trades", lambda: federal.disclosures.jobs.trades_job(conn, deadline, args.budget))
    if args.cmd == "prices":
        deadline = time.time() + args.minutes * 60
        return job(conn, "prices", lambda: federal.disclosures.jobs.prices_job(conn, deadline, args.budget))
    if args.cmd == "networth":
        deadline = time.time() + args.minutes * 60
        return job(conn, "networth", lambda: federal.disclosures.jobs.networth_job(conn, deadline, args.budget))
    if args.cmd == "senate-efd":
        deadline = time.time() + args.minutes * 60
        return job(
            conn,
            "senate-efd",
            lambda: federal.disclosures.jobs.senate_efd_job(conn, deadline, args.budget, trades_too=not args.no_trades),
        )
    if args.cmd == "scans":
        deadline = time.time() + args.minutes * 60
        return job(conn, "scans", lambda: federal.disclosures.jobs.scans_job(conn, deadline, args.budget, args.recheck))
    if args.cmd == "networth-scans":
        deadline = time.time() + args.minutes * 60
        return job(
            conn,
            "networth-scans",
            lambda: federal.disclosures.jobs.networth_scans_job(conn, deadline, args.budget, args.recheck),
        )
    if args.cmd == "votes":
        deadline = time.time() + args.minutes * 60
        return job(conn, "votes", lambda: federal.votes.jobs.sync_votes(conn, deadline, senate_max=args.senate_max))
    if args.cmd == "import-votes":
        return job(conn, "votes", lambda: federal.votes.jobs.import_archived(conn, args.folder))
    return daily(conn, args.minutes, args.bills)


def latest(conn, minutes):
    deadline = time.time() + minutes * 60
    status = job(conn, "votes", lambda: federal.votes.jobs.latest_votes_job(conn, deadline))
    status |= job(conn, "floor", lambda: federal.floor.jobs.floor_job(conn))
    status |= job(
        conn, "trades", lambda: federal.disclosures.jobs.latest_trades_job(conn, deadline, LATEST_TRADE_BUDGET)
    )
    return status


def daily(conn, minutes, bill_budget):
    deadline = time.time() + minutes * 60
    first_run = conn.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0
    status = job(
        conn,
        "members",
        lambda: federal.members.jobs.sync_members(conn, with_history=first_run),
    )
    status |= job(conn, "votes", lambda: federal.votes.jobs.sync_votes(conn, deadline))
    status |= job(conn, "floor", lambda: federal.floor.jobs.floor_job(conn))
    status |= job(conn, "trades", lambda: federal.disclosures.jobs.trades_job(conn, time.time() + 1800, 300))
    status |= job(conn, "scans", lambda: federal.disclosures.jobs.scans_job(conn, time.time() + 1800, SCAN_BUDGET))
    status |= job(conn, "prices", lambda: federal.disclosures.jobs.prices_job(conn, time.time() + 1800, PRICE_BUDGET))
    status |= job(
        conn,
        "networth",
        lambda: federal.disclosures.jobs.networth_job(conn, time.time() + 1200, ANNUAL_BUDGET),
    )
    status |= job(
        conn,
        "senate-efd",
        lambda: federal.disclosures.jobs.senate_efd_job(conn, time.time() + 1200, ANNUAL_BUDGET),
    )
    status |= job(
        conn,
        "networth-scans",
        lambda: federal.disclosures.jobs.networth_scans_job(conn, time.time() + 1800, SCAN_BUDGET),
    )
    status |= job(conn, "bills", lambda: federal.bills.jobs.bills_job(conn, deadline, bill_budget))
    status |= job(
        conn,
        "hearings",
        lambda: federal.hearings.jobs.hearings_job(conn, min(deadline, time.time() + HEARING_MINUTES * 60)),
    )
    status |= job(
        conn,
        "lobbying",
        lambda: federal.lobbying.jobs.lobbying_job(conn, min(deadline, time.time() + LOBBYING_MINUTES * 60)),
    )
    status |= job(conn, "campaigns", lambda: federal.campaigns.jobs.campaigns_job(conn))
    status |= job(conn, "districts", lambda: federal.districts.jobs.districts_job(conn))
    status |= job(conn, "district-shapes", lambda: federal.districts.jobs.shapes_job(conn))
    status |= job(conn, "federal-rules", lambda: federal.rules.jobs.federal_rules_job(conn))
    status |= job(conn, "states", lambda: state.people.jobs.states_job(conn))
    status |= job(
        conn,
        "state-bills",
        lambda: state.bills.jobs.state_bills_job(conn, min(deadline, time.time() + STATE_BILL_MINUTES * 60)),
    )
    status |= job(
        conn,
        "state-descriptions",
        lambda: state.bills.jobs.descriptions_job(conn, min(deadline, time.time() + DESCRIPTION_MINUTES * 60)),
    )
    status |= job(conn, "state-districts", lambda: state.districts.jobs.state_districts_job(conn))
    status |= job(conn, "people", lambda: people.jobs.people_job(conn))
    status |= job(conn, "why", lambda: federal.why.jobs.why_job(conn, min(deadline, time.time() + WHY_MINUTES * 60)))
    status |= job(conn, "backup", backup.run)
    checks.report(conn, lambda line: print(f"[{now()}] {line}", flush=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
