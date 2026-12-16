import re
import xml.etree.ElementTree as ET

from core.db import now
from core.fetch import fetch

SOURCE = "govinfo.gov"
DELAY = (0.5, 1.5)
PURPOSE_HEADING = re.compile(
    r"^(congressional )?(findings|purposes?|sense of|statement of (policy|purpose)|declaration of (policy|purpose))\b"
)


def is_purpose(heading):
    return bool(PURPOSE_HEADING.match(" ".join((heading or "").lower().split())))


def flat(el):
    return " ".join(" ".join(el.itertext()).split())


def section_text(section):
    parts = [" ".join((section.text or "").split())]
    parts += [flat(child) for child in section if child.tag not in ("enum", "header")]
    return "\n".join(p for p in parts if p)


def walk(el, found):
    for child in el:
        if child.tag == "quoted-block":
            continue
        if child.tag == "section":
            heading = " ".join((child.findtext("header") or "").split())
            if is_purpose(heading):
                found.append((heading, section_text(child)))
            continue
        walk(child, found)


def parse_purposes(xml):
    root = ET.fromstring(xml)
    found = []
    preamble = root.find("preamble")
    if preamble is not None:
        clauses = [flat(w) for w in preamble.iter("whereas")]
        if clauses:
            found.append(("Preamble", "\n".join(clauses)))
    for body in root.iter("legis-body"):
        walk(body, found)
    return found


def pending(conn, limit):
    return conn.execute(
        "SELECT v.bill_id, v.version, v.url FROM ("
        " SELECT *, ROW_NUMBER() OVER (PARTITION BY bill_id ORDER BY version_date IS NULL DESC, version_date DESC) AS n"
        " FROM bill_text_versions) v JOIN bills b ON b.id = v.bill_id"
        " WHERE v.n = 1 AND v.read_at IS NULL ORDER BY b.latest_action_date DESC LIMIT ?",
        (limit,),
    ).fetchall()


def save(conn, bill_id, version, purposes):
    conn.execute("DELETE FROM bill_purposes WHERE bill_id=? AND version=?", (bill_id, version))
    conn.executemany(
        "INSERT INTO bill_purposes (bill_id, version, seq, heading, text) VALUES (?, ?, ?, ?, ?)",
        [(bill_id, version, i, heading, text) for i, (heading, text) in enumerate(purposes)],
    )
    conn.execute("UPDATE bill_text_versions SET read_at=? WHERE bill_id=? AND version=?", (now(), bill_id, version))


def sync(conn, deadline, limit, clock):
    read = found = unreadable = 0
    for r in pending(conn, limit):
        if clock() >= deadline:
            break
        xml = fetch(conn, SOURCE, r["url"], delay=DELAY, missing_ok=True)
        if xml is None:
            continue
        try:
            purposes = parse_purposes(xml)
        except ET.ParseError:
            purposes, unreadable = [], unreadable + 1
        save(conn, r["bill_id"], r["version"], purposes)
        conn.commit()
        read += 1
        found += bool(purposes)
    return {"read": read, "with_purposes": found, "unreadable": unreadable}
