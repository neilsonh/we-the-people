import json
from datetime import date, timedelta

from core.db import now, upsert
from core.fetch import fetch
from federal.rules import endpoints as ep

SOURCE = "federalregister.gov"
DELAY = (1.0, 2.0)
PLAIN_COLUMNS = (
    "type",
    "subtype",
    "title",
    "abstract",
    "action",
    "publication_date",
    "signing_date",
    "comments_close_on",
    "effective_on",
    "dates",
    "page_length",
    "start_page",
    "end_page",
    "volume",
    "citation",
    "executive_order_number",
    "presidential_document_number",
    "proclamation_number",
    "html_url",
    "pdf_url",
    "raw_text_url",
    "full_text_xml_url",
    "comment_url",
    "regulations_dot_gov_url",
    "correction_of",
)
LIST_COLUMNS = ("docket_ids", "cfr_references", "topics")


def months(start, end):
    spans = []
    while start <= end:
        following = date(start.year + start.month // 12, start.month % 12 + 1, 1)
        spans.append((start, min(end, following - timedelta(days=1))))
        start = following
    return spans


def parse_agencies(text):
    return [
        {
            "id": a["id"],
            "parent_id": a.get("parent_id"),
            "name": a["name"],
            "short_name": a.get("short_name"),
            "slug": a.get("slug"),
            "url": a.get("url"),
            "agency_url": a.get("agency_url"),
            "description": a.get("description"),
        }
        for a in json.loads(text)
    ]


def flag(value):
    return None if value is None else int(bool(value))


def parse_document(d):
    correction_of = d.get("correction_of")
    row = {"document_number": d["document_number"]} | {c: d.get(c) for c in PLAIN_COLUMNS}
    row |= {c: json.dumps(d.get(c) or []) for c in LIST_COLUMNS}
    row["significant"] = flag(d.get("significant"))
    row["president"] = (d.get("president") or {}).get("identifier")
    row["correction_of_number"] = correction_of.rstrip("/").rsplit("/", 1)[-1] if correction_of else None
    agencies = [
        {
            "document_number": d["document_number"],
            "position": position,
            "agency_id": a.get("id"),
            "name": a.get("name"),
            "raw_name": a.get("raw_name"),
        }
        for position, a in enumerate(d.get("agencies") or [], 1)
    ]
    details = d.get("regulation_id_number_info") or {}
    rins = [
        {
            "document_number": d["document_number"],
            "rin": rin,
            "title": (details.get(rin) or {}).get("title"),
            "priority_category": (details.get(rin) or {}).get("priority_category"),
            "issue": (details.get(rin) or {}).get("issue"),
            "html_url": (details.get(rin) or {}).get("html_url"),
        }
        for rin in dict.fromkeys(d.get("regulation_id_numbers") or [])
    ]
    return row, agencies, rins


def parse_page(text):
    page = json.loads(text)
    if "count" not in page:
        raise ValueError(f"Federal Register page has no count: {text[:200]}")
    return page.get("results") or [], int(page["count"]), int(page.get("total_pages") or 0)


def fetch_span(conn, start, end):
    found, page = {}, 1
    while True:
        url = ep.DOCUMENTS.format(start=start.isoformat(), end=end.isoformat(), page=page)
        results, count, pages = parse_page(fetch(conn, SOURCE, url, delay=DELAY))
        for d in results:
            found[d["document_number"]] = d
        if page >= pages or not results:
            break
        page += 1
    if len(found) != count:
        raise ValueError(f"Federal Register {start} to {end}: got {len(found)} of {count} documents")
    return list(found.values())


def save_documents(conn, documents):
    stamp = now()
    rows, agencies, rins = [], [], []
    for d in documents:
        row, its_agencies, its_rins = parse_document(d)
        rows.append(row | {"fetched_at": stamp})
        agencies += its_agencies
        rins += its_rins
    numbers = [r["document_number"] for r in rows]
    upsert(conn, "federal_register_documents", rows, ["document_number"])
    for table in ("federal_register_document_agencies", "federal_register_document_rins"):
        conn.execute(f"DELETE FROM {table} WHERE document_number = ANY(?)", (numbers,))
    upsert(conn, "federal_register_document_agencies", agencies, ["document_number", "position"])
    upsert(conn, "federal_register_document_rins", rins, ["document_number", "rin"])
    return len(rows)


def sync_span(conn, start, end):
    saved = save_documents(conn, fetch_span(conn, start, end))
    conn.commit()
    return saved


def sync_agencies(conn):
    rows = parse_agencies(fetch(conn, SOURCE, ep.AGENCIES, delay=DELAY))
    if not rows:
        raise ValueError("Federal Register returned no agencies")
    stamp = now()
    saved = upsert(conn, "federal_register_agencies", [r | {"fetched_at": stamp} for r in rows], ["id"])
    conn.commit()
    return saved


def newest_publication(conn):
    newest = conn.execute("SELECT MAX(publication_date) FROM federal_register_documents").fetchone()[0]
    return date.fromisoformat(newest) if newest else None
