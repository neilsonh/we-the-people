import argparse
import collections
import difflib
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from house_disclosures import parse  # noqa: E402

OWNER = {None: "self", "SP": "spouse", "JT": "joint", "DC": "dependent"}
FIELDS = [
    "owner",
    "asset",
    "asset_type",
    "ticker",
    "transaction_type",
    "trade_date",
    "notification_date",
    "amount_min",
    "amount_max",
]


def key(t):
    return (t["transaction_type"], t["trade_date"], t["notification_date"], t["asset_type"])


def score(o, n):
    if key(o) != key(n):
        return None
    tail = difflib.SequenceMatcher(a=norm(o["asset"])[-30:], b=norm(n["asset"])[-30:]).ratio()
    return 1 + tail + (0.5 if o["owner"] == n["owner"] else 0) + (0.5 if o["amount_min"] == n["amount_min"] else 0)


def align(old, new):
    a, b = len(old), len(new)
    best = [[0.0] * (b + 1) for _ in range(a + 1)]
    for i in range(a - 1, -1, -1):
        for j in range(b - 1, -1, -1):
            s = score(old[i], new[j])
            best[i][j] = max(best[i + 1][j], best[i][j + 1], (s + best[i + 1][j + 1]) if s is not None else 0)
    i = j = 0
    pairs, lone_old, lone_new = [], [], []
    while i < a and j < b:
        s = score(old[i], new[j])
        if s is not None and abs(best[i][j] - (s + best[i + 1][j + 1])) < 1e-9:
            pairs.append((old[i], new[j]))
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            lone_old.append(old[i])
            i += 1
        else:
            lone_new.append(new[j])
            j += 1
    return pairs, lone_old + old[i:], lone_new + new[j:]


def norm(s):
    return " ".join((s or "").split())


def explain(field, o, n):
    oa, na = norm(o["asset"]), norm(n["asset"])
    junk = oa != na and oa.endswith(na) and len(oa) > len(na)
    if field == "asset":
        if not oa:
            return "old: empty asset name"
        if junk:
            return "old: stray text from the line(s) above prepended"
        if na.endswith(oa) or na.replace(" ", "").endswith(oa.replace(" ", "")):
            return "old: asset name cut short (first wrapped line(s) dropped)"
        if oa.replace(" ", "") == na.replace(" ", ""):
            return "whitespace only"
        return "other"
    if field == "owner":
        if o["owner"] == "self" and (junk or not oa or re.search(r"\b(SP|JT|DC)\b", o["asset"] or "")):
            return "old: owner code lost with stray text"
        if o["owner"] == "self":
            return "old: owner code missed (spot-checked: PDF shows SP/JT/DC)"
        return "other"
    if field == "ticker":
        if o["ticker"] is None and n["ticker"] and "$" in n["ticker"]:
            return "new: preferred-share tickers like T$A"
        if o["ticker"] is None and n["ticker"] and n["asset_type"] not in ("ST", "OP", "EF", "OT"):
            return "new: ticker read for non-stock asset types"
        if o["ticker"] is None and n["ticker"]:
            return "old: ticker missed because asset name was lost"
        if o["ticker"] and n["ticker"] is None and o["ticker"] in ("NYSE", "NASDAQ", "US", "USD", "LLC", "LP"):
            return "new: exchange/suffix words are not tickers"
        if o["ticker"] and n["ticker"] and oa != na:
            return "old: ticker came from a neighbouring row's text"
        return "other"
    if field in ("amount_min", "amount_max"):
        if o[field] is None and n["amount_min"] is not None and n["amount_min"] == n["amount_max"]:
            return "new: exact dollar figures kept (flagged)"
        if o[field] is None:
            return "old: amount split over lines not read"
        return "other"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("db")
    ap.add_argument("pdfs")
    ap.add_argument("--out", default="reports/compare.json")
    args = ap.parse_args()
    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    pdfs = {p.stem: p for p in Path(args.pdfs).rglob("*.pdf")}
    diffs = collections.Counter()
    examples = collections.defaultdict(list)
    totals = collections.Counter()
    for (fid,) in conn.execute("SELECT filing_id FROM ptr_filings WHERE status='parsed' ORDER BY filing_id"):
        if fid not in pdfs:
            totals["pdf_missing"] += 1
            continue
        old = [dict(r) for r in conn.execute("SELECT * FROM stock_trades WHERE filing_id=? ORDER BY seq", (fid,))]
        for t in old:
            t["owner"] = OWNER.get(t["owner"], t["owner"])
            t["notification_date"] = t.pop("notified_date")
        new = [t.__dict__ for t in parse(pdfs[fid]).trades]
        totals["filings"] += 1
        totals["old_rows"] += len(old)
        totals["new_rows"] += len(new)
        pairs, lone_old, lone_new = align(old, new)
        for t in lone_old:
            diffs["only_in_db"] += 1
            examples["only_in_db"].append({"filing": fid, "db": {f: t[f] for f in FIELDS}})
        for t in lone_new:
            diffs["only_in_new"] += 1
            examples["only_in_new"].append({"filing": fid, "new": {f: t[f] for f in FIELDS}, "page": t["page"]})
        for o, n in pairs:
            totals["aligned"] += 1
            for f in FIELDS:
                if o[f] != n[f]:
                    why = explain(f, o, n)
                    diffs[f"{f}: {why}"] += 1
                    examples[f"{f}: {why}"].append(
                        {
                            "filing": fid,
                            "page": n["page"],
                            "db": o[f],
                            "new": n[f],
                            "db_asset": o["asset"],
                            "new_asset": n["asset"],
                        }
                    )
    report = {"totals": dict(totals), "differences": dict(diffs), "examples": examples}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=1, default=str))
    print(json.dumps({"totals": totals, "differences": dict(sorted(diffs.items()))}, indent=1))


if __name__ == "__main__":
    main()
