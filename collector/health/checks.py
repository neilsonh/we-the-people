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
        "House paper reports have waited over a week to be read",
        0,
        "SELECT COUNT(*) FILTER (WHERE status = 'paper' AND filing_date < to_char(now() - interval '7 days', 'YYYY-MM-DD')),"
        " COUNT(*) FROM (SELECT status, filing_date FROM ptr_filings WHERE chamber = 'house'"
        " UNION ALL SELECT status, filing_date FROM annual_filings WHERE source_url ILIKE '%house.gov%') AS reports",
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
        " (SELECT MAX(CASE WHEN status = 'complete' THEN finished_at END) AS done FROM crawl_runs"
        " WHERE job NOT LIKE 'import-%' GROUP BY job) AS per_job",
    ),
    (
        "lobbying reports name a bill we do not have",
        0.02,
        "SELECT SUM((b.id IS NULL)::int), COUNT(*) FROM lobbying_bills l LEFT JOIN bills b ON b.id = l.bill_id",
    ),
    (
        "members in office with an FEC ID have no campaign totals",
        0.03,
        "SELECT SUM((NOT EXISTS (SELECT 1 FROM member_campaign_money c WHERE c.bioguide_id = m.bioguide_id))::int),"
        " COUNT(*) FROM members m WHERE m.in_office = 1"
        " AND EXISTS (SELECT 1 FROM member_fec_ids f WHERE f.bioguide_id = m.bioguide_id)",
    ),
    (
        "members in office have no Census facts",
        0.01,
        "SELECT SUM((NOT EXISTS (SELECT 1 FROM member_census c WHERE c.bioguide_id = m.bioguide_id))::int), COUNT(*)"
        " FROM members m WHERE m.in_office = 1 AND m.state NOT IN ('AS', 'GU', 'MP', 'VI')",
    ),
    (
        "states with no legislators in office",
        0.0,
        "SELECT CASE WHEN COUNT(*) = 0 THEN 0 ELSE 52 - COUNT(DISTINCT state) END, 52"
        " FROM state_people WHERE in_office = 1",
    ),
    (
        "states with no committees",
        0.0,
        "SELECT CASE WHEN COUNT(*) = 0 THEN 0 ELSE 52 - COUNT(DISTINCT state) END, 52"
        " FROM state_committees WHERE active = 1",
    ),
    (
        "states with no bills",
        0.0,
        "SELECT CASE WHEN COUNT(*) = 0 THEN 0 ELSE 52 - COUNT(DISTINCT state) END, 52 FROM state_bills",
    ),
    (
        "state sessions waiting to be read",
        0.2,
        "SELECT COUNT(*) FILTER (WHERE loaded_updated_at IS DISTINCT FROM file_updated_at), GREATEST(COUNT(*), 1)"
        " FROM state_sessions WHERE loaded_updated_at IS NOT NULL",
    ),
    (
        "Utah bills with no description",
        0.05,
        "SELECT SUM((general IS NULL AND highlights IS NULL)::int), COUNT(*) FROM state_bill_descriptions WHERE state = 'UT'",
    ),
    (
        "states with no governor in office",
        0.04,
        "SELECT CASE WHEN COUNT(*) = 0 THEN 0 ELSE 52 - COUNT(DISTINCT state) FILTER (WHERE title IN ('Governor', 'Mayor')) END, 52"
        " FROM state_people WHERE in_office = 1 AND chamber = 'executive'",
    ),
    (
        "outside IDs are in conflict and wait for a person to decide",
        0,
        "SELECT COUNT(*), (SELECT COUNT(*) FROM person_ids) FROM person_id_conflicts",
    ),
    (
        "people in office have no permanent ID",
        0,
        "SELECT SUM((i.person_id IS NULL)::int), COUNT(*) FROM ("
        " SELECT 'bioguide' AS scheme, bioguide_id AS value FROM members WHERE in_office = 1"
        " UNION ALL SELECT 'openstates', id FROM state_people WHERE in_office = 1) AS o"
        " LEFT JOIN person_ids i USING (scheme, value)",
    ),
    (
        "House members in office have no district outline",
        0.0,
        "SELECT SUM((NOT EXISTS (SELECT 1 FROM member_district_shapes s WHERE s.bioguide_id = m.bioguide_id))::int),"
        " COUNT(*) FROM members m WHERE m.in_office = 1 AND m.chamber = 'house'",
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
