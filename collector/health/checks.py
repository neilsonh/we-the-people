CHECKS = (
    ("trades have no asset name", 0, "SELECT SUM((TRIM(asset) = '')::int), COUNT(*) FROM stock_trades"),
    (
        "trades have an impossible date",
        0,
        "SELECT SUM((t.trade_date > f.filing_date OR t.notified_date > f.filing_date OR t.notified_date < t.trade_date)::int),"
        " COUNT(*) FROM stock_trades t JOIN ptr_filings f USING (filing_id)",
    ),
    (
        "trades are counted in more than one report",
        0.01,
        "SELECT SUM(n - 1), SUM(n) FROM (SELECT COUNT(DISTINCT filing_id) AS n FROM current_trades"
        " WHERE bioguide_id IS NOT NULL AND trade_date IS NOT NULL"
        " GROUP BY bioguide_id, owner, asset, transaction_type, trade_date, amount_min) AS per_trade",
    ),
    (
        "House trade reports were not read in full",
        0.01,
        "SELECT SUM((status = 'failed' OR error ILIKE 'read %')::int), COUNT(*) FROM ptr_filings WHERE chamber = 'house'",
    ),
    (
        "members in office have no website",
        0.02,
        "SELECT SUM((website IS NULL OR website = '')::int), COUNT(*) FROM member_profile WHERE in_office = 1",
    ),
    ("trade reports match no member", 0.05, "SELECT SUM((bioguide_id IS NULL)::int), COUNT(*) FROM ptr_filings"),
    (
        "jobs have not completed in 3 days",
        0,
        "SELECT SUM((done IS NULL OR done < to_char(now() AT TIME ZONE 'UTC' - interval '3 days', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'))::int), COUNT(*) FROM"
        " (SELECT MAX(CASE WHEN status = 'complete' THEN finished_at END) AS done FROM crawl_runs GROUP BY job) AS per_job",
    ),
)


def failing(conn):
    out = []
    for what, allowed, sql in CHECKS:
        bad, total = conn.execute(sql).fetchone()
        if (bad or 0) > allowed * (total or 0):
            out.append(f"{bad:,} of {total:,} {what}")
    return out


def report(conn, log):
    problems = failing(conn)
    for p in problems:
        log(f"data check: {p}")
    if not problems:
        log(f"data checks: all {len(CHECKS)} fine")
