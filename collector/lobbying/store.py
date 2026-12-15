from core.db import upsert

CHILDREN = ("lobbying_activity_lobbyists", "lobbying_activity_targets", "lobbying_bills", "lobbying_activities")


def save_filing(conn, parsed):
    uuid = parsed["filing"]["filing_uuid"]
    upsert(conn, "lobbying_filings", [parsed["filing"]], ["filing_uuid"])
    for table in CHILDREN:
        conn.execute(f"DELETE FROM {table} WHERE filing_uuid=?", (uuid,))
    tag = lambda rows: [{"filing_uuid": uuid, **r} for r in rows]
    upsert(conn, "lobbying_activities", tag(parsed["activities"]), ["filing_uuid", "seq"])
    upsert(conn, "lobbying_activity_lobbyists", tag(parsed["lobbyists"]), ["filing_uuid", "seq", "lobbyist_id"])
    upsert(conn, "lobbying_activity_targets", tag(parsed["targets"]), ["filing_uuid", "seq", "entity_id"])
    upsert(conn, "lobbying_bills", tag(parsed["bills"]), ["filing_uuid", "seq", "bill_id"])


def save_contributions(conn, parsed):
    uuid = parsed["report"]["filing_uuid"]
    upsert(conn, "lobbying_contribution_reports", [parsed["report"]], ["filing_uuid"])
    conn.execute("DELETE FROM lobbying_contributions WHERE filing_uuid=?", (uuid,))
    upsert(
        conn, "lobbying_contributions", [{"filing_uuid": uuid, **i} for i in parsed["items"]], ["filing_uuid", "seq"]
    )
