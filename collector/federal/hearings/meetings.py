import json
from datetime import datetime, timedelta

from core.db import upsert, utc_stamp
from core.fetch import fetch
from federal.hearings import endpoints as ep

SOURCE = "api.congress.gov"
DELAY = (1.0, 2.0)


def list_url(congress, since, offset):
    url = ep.COMMITTEE_MEETINGS.format(congress=congress, offset=offset)
    return url + (f"&fromDateTime={since}" if since else "")


def parse_list(text):
    data = json.loads(text)
    rows = [
        {
            "event_id": str(m["eventId"]),
            "congress": int(m["congress"]),
            "chamber": (m.get("chamber") or "").lower() or None,
            "listed_updated": utc_stamp(m.get("updateDate")),
        }
        for m in data.get("committeeMeetings", [])
    ]
    return rows, (data.get("pagination") or {}).get("next") is not None


def committee_id(system_code):
    code = (system_code or "").upper()
    return code[:-2] if code.endswith("00") else code or None


def nomination_citation(item):
    part = str(item.get("part") or "00")
    return f"PN{item['number']}" + ("" if int(part) == 0 else f"-{int(part)}")


def related(items):
    out = []
    for b in items.get("bills") or []:
        out.append(("bill", f"{b['type'].lower()}{int(b['number'])}-{b['congress']}"))
    for n in items.get("nominations") or []:
        out.append(("nomination", nomination_citation(n)))
    for t in items.get("treaties") or []:
        out.append(("treaty", f"td{t.get('number')}{t.get('suffix') or ''}-{t.get('congress')}"))
    return sorted(set(out))


def parse_meeting(text):
    m = json.loads(text)["committeeMeeting"]
    location = m.get("location") or {}
    transcripts = m.get("hearingTranscript") or []
    documents = [("meeting", d) for d in m.get("meetingDocuments") or []]
    documents += [("witness", d) for d in m.get("witnessDocuments") or []]
    documents += [
        ("video", {"documentType": "Video", "name": v.get("name"), "url": v.get("url")}) for v in m.get("videos") or []
    ]
    return {
        "meeting": {
            "meeting_type": m.get("type"),
            "status": m.get("meetingStatus"),
            "meeting_date": m.get("date"),
            "title": " ".join((m.get("title") or "").split()) or None,
            "building": location.get("building"),
            "room": location.get("room"),
            "transcript_url": transcripts[0].get("url") if transcripts else None,
        },
        "committees": [
            {"system_code": c["systemCode"], "committee_id": committee_id(c["systemCode"]), "name": c.get("name")}
            for c in m.get("committees") or []
            if c.get("systemCode")
        ],
        "witnesses": [
            {"seq": i, "name": w.get("name"), "position": w.get("position"), "organization": w.get("organization")}
            for i, w in enumerate(m.get("witnesses") or [])
        ],
        "documents": [
            {
                "seq": i,
                "source": source,
                "document_type": d.get("documentType"),
                "name": d.get("name"),
                "description": d.get("description"),
                "format": d.get("format"),
                "url": d.get("url"),
            }
            for i, (source, d) in enumerate(documents)
        ],
        "items": [{"kind": k, "ref": r} for k, r in related(m.get("relatedItems") or {})],
    }


def queue(conn, rows):
    for r in rows:
        conn.execute(
            "INSERT INTO committee_meetings (event_id, congress, chamber, listed_updated) VALUES (?, ?, ?, ?)"
            " ON CONFLICT (event_id) DO UPDATE SET listed_updated = excluded.listed_updated",
            (r["event_id"], r["congress"], r["chamber"], r["listed_updated"]),
        )


def save(conn, event_id, parsed, listed_updated):
    sets = ", ".join(f"{k}=?" for k in parsed["meeting"])
    conn.execute(
        f"UPDATE committee_meetings SET {sets}, fetched_updated=? WHERE event_id=?",
        [*parsed["meeting"].values(), listed_updated, event_id],
    )
    for table in ("committees", "witnesses", "documents", "items"):
        conn.execute(f"DELETE FROM committee_meeting_{table} WHERE event_id=?", (event_id,))
    upsert(
        conn,
        "committee_meeting_committees",
        [{"event_id": event_id, **c} for c in parsed["committees"]],
        ["event_id", "system_code"],
    )
    upsert(
        conn,
        "committee_meeting_witnesses",
        [{"event_id": event_id, **w} for w in parsed["witnesses"]],
        ["event_id", "seq"],
    )
    upsert(
        conn,
        "committee_meeting_documents",
        [{"event_id": event_id, **d} for d in parsed["documents"]],
        ["event_id", "seq"],
    )
    upsert(
        conn,
        "committee_meeting_items",
        [{"event_id": event_id, **i} for i in parsed["items"]],
        ["event_id", "kind", "ref"],
    )


def since(conn):
    newest = conn.execute("SELECT MAX(listed_updated) FROM committee_meetings").fetchone()[0]
    if not newest:
        return None
    return (datetime.strptime(newest, "%Y-%m-%dT%H:%M:%SZ") - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def sync(conn, key, congress, deadline, clock, limit=5000):
    headers = {"X-Api-Key": key}
    start, offset, listed = since(conn), 0, 0
    while True:
        rows, more = parse_list(fetch(conn, SOURCE, list_url(congress, start, offset), headers=headers, delay=DELAY))
        queue(conn, rows)
        conn.commit()
        listed += len(rows)
        if not more or not rows:
            break
        offset += len(rows)
    fetched = 0
    due = conn.execute(
        "SELECT event_id, congress, chamber, listed_updated FROM committee_meetings"
        " WHERE fetched_updated IS NULL OR fetched_updated < listed_updated ORDER BY listed_updated DESC LIMIT ?",
        (limit,),
    ).fetchall()
    for r in due:
        if clock() >= deadline:
            break
        url = ep.COMMITTEE_MEETING.format(congress=r["congress"], chamber=r["chamber"], event_id=r["event_id"])
        text = fetch(conn, SOURCE, url, headers=headers, delay=DELAY, missing_ok=True)
        if text is None:
            continue
        save(conn, r["event_id"], parse_meeting(text), r["listed_updated"])
        conn.commit()
        fetched += 1
    return {"listed": listed, "fetched": fetched, "waiting": len(due) - fetched}
