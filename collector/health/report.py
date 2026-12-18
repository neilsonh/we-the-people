def status(conn):
    q = lambda sql: conn.execute(sql).fetchall()
    for table in (
        "members",
        "terms",
        "committees",
        "committee_members",
        "bills",
        "bill_summaries",
        "bill_cosponsors",
        "bill_actions",
        "roll_calls",
        "votes",
        "ptr_filings",
        "stock_trades",
        "stock_prices",
        "trade_returns",
        "annual_filings",
        "annual_assets",
        "bill_amendments",
        "committee_meetings",
        "nominations",
        "lobbying_filings",
        "lobbying_bills",
        "lobbying_contributions",
        "campaign_totals",
        "campaign_contributions",
        "census_profiles",
        "district_shapes",
        "state_people",
        "state_committees",
        "state_committee_members",
        "state_bills",
        "state_votes",
        "people",
        "person_ids",
    ):
        print(f"{table}: {q(f'SELECT COUNT(*) FROM {table}')[0][0]}")
    print("in office:", q("SELECT COUNT(*) FROM members WHERE in_office=1")[0][0])
    print(
        "bills queued:",
        q("SELECT COUNT(*) FROM bill_files WHERE fetched_modified IS NULL OR listed_modified > fetched_modified")[0][0],
        "of",
        q("SELECT COUNT(*) FROM bill_files")[0][0],
    )
    print(
        "roll calls by chamber/category:",
        [tuple(r) for r in q("SELECT chamber, category, COUNT(*) FROM roll_calls GROUP BY 1, 2 ORDER BY 1, 3 DESC")],
    )
    print("latest vote days:", [tuple(r) for r in q("SELECT chamber, MAX(vote_date) FROM roll_calls GROUP BY 1")])
    print(
        "trade filings by chamber/status:",
        [tuple(r) for r in q("SELECT chamber, status, COUNT(*) FROM ptr_filings GROUP BY 1, 2 ORDER BY 1, 3 DESC")],
    )
    print(
        "trades matched to a member:",
        q("SELECT COUNT(*) FROM stock_trades WHERE bioguide_id IS NOT NULL")[0][0],
        "latest trade:",
        q("SELECT MAX(trade_date) FROM stock_trades")[0][0],
    )
    print("became law:", q("SELECT COUNT(*) FROM bills WHERE became_law_date IS NOT NULL")[0][0])
    for r in q("SELECT * FROM crawl_runs ORDER BY id DESC LIMIT 6"):
        print(
            f"run {r['id']} {r['job']} {r['status']}: {r['started_at']} -> {r['finished_at'] or '…'} {r['note'] or ''}"[
                :300
            ]
        )
    for r in q("SELECT * FROM source_state WHERE failures > 0"):
        print(
            f"source {r['source']}: failures={r['failures']} paused_until={r['paused_until']} {r['last_error'] or ''}"
        )
    return 0
