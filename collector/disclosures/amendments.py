import re
from collections import Counter, defaultdict

TITLE = re.compile(r"for (\d\d/\d\d/\d{4})(?: \(Amendment ?(\d*)\))?\s*$")
RESTATED = 0.5


def update(conn):
    conn.execute("UPDATE stock_trades SET replaced_by = NULL WHERE replaced_by IS NOT NULL")
    result = {"senate_reports": senate(conn), "house_trades": house(conn)}
    conn.commit()
    return result


def version(title):
    m = TITLE.search(title or "")
    return (m[1], 0 if m[2] is None else int(m[2] or 1)) if m else None


def senate(conn):
    reports = defaultdict(list)
    for f in conn.execute(
        "SELECT * FROM ptr_filings WHERE chamber = 'senate' AND status = 'parsed' AND bioguide_id IS NOT NULL"
    ):
        day, number = version(f["title"]) or (None, 0)
        reports[f["bioguide_id"]].append((f["filing_date"] or "", number, f["filing_id"], day))
    replaced = 0
    for versions in reports.values():
        standing = {}
        for _, number, filing_id, day in sorted(versions, key=lambda v: v[:3]):
            rows = conn.execute("SELECT * FROM stock_trades WHERE filing_id = ?", (filing_id,)).fetchall()
            shares = [
                (restated(old, rows, same_report=day == old_day), old_number, old_id)
                for old_id, (old_day, old_number, old) in standing.items()
                if old_number < number
            ]
            if shares and max(shares)[0] >= RESTATED:
                old_id = max(shares)[2]
                conn.execute("UPDATE stock_trades SET replaced_by = ? WHERE filing_id = ?", (filing_id, old_id))
                del standing[old_id]
                replaced += 1
            standing[filing_id] = (day, number, rows)
    return replaced


def restated(old, new, same_report):
    name = lambda t: (t["ticker"] or t["asset"].casefold(), side(t))
    numbers = lambda t: (t["trade_date"], t["amount_min"], side(t))
    keys = (name, numbers) if same_report else (lambda t: name(t) + numbers(t),)
    shared = max((Counter(map(key, old)) & Counter(map(key, new))).total() for key in keys)
    return shared / max(len(old), len(new), 1)


def side(t):
    return "sale" if t["transaction_type"].startswith("sale") else t["transaction_type"]


def house(conn):
    trades = defaultdict(list)
    for t in conn.execute(
        "SELECT t.*, f.filing_date FROM stock_trades t JOIN ptr_filings f USING (filing_id)"
        " WHERE f.chamber = 'house' AND t.bioguide_id IS NOT NULL ORDER BY f.filing_date, t.filing_id, t.seq"
    ):
        trades[t["bioguide_id"]].append(t)
    replaced = set()
    for rows in trades.values():
        for i, fix in enumerate(rows):
            if not fix["change"]:
                continue
            found = original(fix, [t for t in rows[:i] if (t["filing_id"], t["seq"]) not in replaced])
            if found:
                replaced.add((found["filing_id"], found["seq"]))
                conn.execute(
                    "UPDATE stock_trades SET replaced_by = ? WHERE filing_id = ? AND seq = ?",
                    (fix["filing_id"], found["filing_id"], found["seq"]),
                )
    return len(replaced)


def original(fix, earlier):
    same = [
        t
        for t in earlier
        if t["filing_id"] != fix["filing_id"]
        and t["change"] != "Deleted"
        and side(t) == side(fix)
        and same_asset(t, fix)
    ]
    exact = [t for t in same if t["trade_date"] == fix["trade_date"]]
    if exact:
        return max(exact, key=lambda t: (t["owner"] == fix["owner"], t["amount_min"] == fix["amount_min"]))
    near = [t for t in same if one_slip(t["trade_date"], fix["trade_date"])]
    return near[0] if len(near) == 1 else None


def same_asset(a, b):
    if a["ticker"] and b["ticker"]:
        return a["ticker"] == b["ticker"]
    return a["asset"].casefold() == b["asset"].casefold()


def one_slip(a, b):
    if not a or not b:
        return True
    return sum(x != y for x, y in zip(a.split("-"), b.split("-"))) == 1
