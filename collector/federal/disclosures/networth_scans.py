import json
import re
from collections import defaultdict
from pathlib import Path

from core.settings import DATA, setting
from federal.disclosures import networth, readers, scans

CHECKED_FILE = Path(__file__).resolve().parent / "networth_checked.json"
OWNERS = {"": "self", "SP": "spouse", "JT": "joint", "DC": "dependent"}
RANGES = (
    (15001, 50000),
    (50001, 100000),
    (100001, 250000),
    (250001, 500000),
    (500001, 1000000),
    (1000001, 5000000),
    (5000001, 25000000),
    (25000001, 50000000),
)


def columns(letters, *first):
    out = [(low, high, f"${low:,} - ${high:,}") for low, high in (*first, *RANGES)]
    out += [(50000001, None, "Over $50,000,000"), (1000001, None, "Spouse/DC Over $1,000,000")]
    return dict(zip(letters, out, strict=True))


VALUES = {
    "A": (0, 0, "None"),
    "U": (None, None, "Undetermined"),
    "": (None, None, ""),
    **columns("BCDEFGHIJKLM", (1, 1000), (1001, 15000)),
}
AMOUNTS = columns("ABCDEFGHIJK", (10001, 15000))

KINDS = ["assets", "debts", "transactions", "other_schedule", "cover", "statement", "letter", "other"]
SORT_PROMPT = f"""{scans.TOP_PROMPT}
Also say what kind of page it is, from its title and column headings:
- assets: Schedule A, Assets and "Unearned Income" (columns for value of asset, type of income, amount of income), \
including typed continuation sheets with those columns
- debts: Schedule D, Liabilities (it may share the page with Schedule E, Positions)
- transactions: Schedule B (purchase/sale, date, amount of transaction)
- other_schedule: only Schedule C, E, F, G, H or I
- cover: the first page with the yes/no questions
- statement: an attached bank or brokerage statement
- letter: a letter to the Clerk
- other: anything else, or blank"""
ASSETS_PROMPT = """This is one page of a US House Financial Disclosure Report, Schedule A (assets). List every row a \
filer filled in, top to bottom. Skip the printed example rows (Mega Corp Stock, Simon & Schuster, ABC Hedge Fund) and \
empty rows.
- owner: SP, DC or JT as in the left column, or "" if blank.
- asset: the asset name as written, joining wrapped lines.
- heading: true if the row only names an account, trust or group whose holdings are listed below it and nothing is \
marked in the value columns.
- value: the letter of the marked column in Block B, Value of Asset. Columns from the left: A None; B $1-$1,000; \
C $1,001-$15,000; D $15,001-$50,000; E $50,001-$100,000; F $100,001-$250,000; G $250,001-$500,000; \
H $500,001-$1,000,000; I $1,000,001-$5,000,000; J $5,000,001-$25,000,000; K $25,000,001-$50,000,000; \
L over $50,000,000; M spouse/dependent child asset over $1,000,000. If words are written there instead, such as \
"Undetermined", write U. If nothing is marked, write "". An EIF mark sits just left of Block B and is not a value.
- income: the roman numeral of the marked column in Block D, Amount of Income. Columns from the left: I None; \
II $1-$200; III $201-$1,000; IV $1,001-$2,500; V $2,501-$5,000; VI $5,001-$15,000; VII $15,001-$50,000; \
VIII $50,001-$100,000; IX $100,001-$1,000,000; X $1,000,001-$5,000,000; XI over $5,000,000; XII spouse/dependent child \
income over $1,000,000. If nothing is marked, write "".
Follow each row carefully across to its marks. If something cannot be read, use "?". Never guess.
handwritten: true if any asset name or mark in the filled-in rows is written by hand. Ignore the name box, page numbers \
and stamps.
note: if the page points to an attachment or says something else that matters to the values, quote it, else ""."""
DEBTS_PROMPT = """This is one page of a US House Financial Disclosure Report with Schedule D (liabilities). List every \
liability row a filer filled in, top to bottom. Skip the printed example row (First Bank of Wilmington), empty rows, \
"None" or "N/A", and everything in Schedule E (positions).
- owner: SP, DC or JT as in the left column, or "" if blank.
- creditor, incurred (date liability incurred) and type (type of liability): as written, joining wrapped lines.
- amount: the letter of the marked column. Columns from the left: A $10,001-$15,000; B $15,001-$50,000; \
C $50,001-$100,000; D $100,001-$250,000; E $250,001-$500,000; F $500,001-$1,000,000; G $1,000,001-$5,000,000; \
H $5,000,001-$25,000,000; I $25,000,001-$50,000,000; J over $50,000,000; K spouse/dependent child liability over \
$1,000,000. If nothing is marked, write "".
If something cannot be read, use "?". Never guess.
handwritten: true if any liability row is written by hand. Ignore the name box, page numbers and stamps.
note: if the page points to an attachment or says something else that matters to the amounts, quote it, else ""."""

TEXT, FLAG = {"type": "string"}, {"type": "boolean"}
SORT_SCHEMA = scans.obj(top=scans.TOP_SCHEMA["properties"]["top"], kind={"type": "string", "enum": KINDS})


def page_schema(**fields):
    return scans.obj(rows={"type": "array", "items": scans.obj(**fields)}, handwritten=FLAG, note=TEXT)


READ = {
    "assets": (ASSETS_PROMPT, page_schema(owner=TEXT, asset=TEXT, heading=FLAG, value=TEXT, income=TEXT)),
    "debts": (DEBTS_PROMPT, page_schema(owner=TEXT, creditor=TEXT, incurred=TEXT, type=TEXT, amount=TEXT)),
}


def sync(conn, deadline, budget, recheck=False):
    done = defaultdict(int)
    key, checked = setting("OPENROUTER_API_KEY"), json.loads(CHECKED_FILE.read_text())
    if key:
        readers.forget_old_keys(conn, key)
    allowance = readers.Allowance(key, deadline, budget)
    todo = conn.execute(
        "SELECT * FROM annual_filings WHERE source_url ILIKE ? AND (status IN ('paper', 'review')"
        " OR (? AND status = 'parsed' AND read_by = ?)) ORDER BY filing_date, filing_id",
        (networth.HOUSE_PDFS, recheck, readers.READERS[0]),
    ).fetchall()
    for f in todo:
        entry = checked.get(f["filing_id"])
        if f["status"] == "review" and (entry is None or "review" in entry):
            continue
        if entry is not None and "fix" not in entry:
            done[save_checked(conn, f, entry)] += 1
            continue
        folder = DATA / "raw" / "annual" / str(f["report_year"])
        needs_person = entry is not None or f["report_type"] == "amendment"
        try:
            answers, read_by = readers.gather(
                folder,
                f["filing_id"],
                scans.Images(conn, networth.SOURCE, f, folder),
                lambda image, model: read_page(conn, image, key, model),
                settled,
                allowance,
                readers=1 if needs_person else readers.ALL,
            )
        except readers.OutOfTime:
            done["left"] += 1
            continue
        except IOError as e:
            scans.note_failure(conn, "annual_filings", f["filing_id"], e)
            done["failed"] += 1
            continue
        pages, unsure = [a[0] for a in answers], []
        if not needs_person:
            pages, unsure = agree(answers)
        assets, debts, problems = from_reading({"pages": pages}, f["report_type"], entry and entry["fix"])
        problems += unsure
        save(conn, f, assets, debts, problems, read_by if entry is None else "checked")
        done["review" if problems else "read" if entry is None else "checked"] += 1
    return {**done, "pages": allowance.sent, "cost": round(allowance.cost, 3)}


def page_mark(page):
    if page["kind"] == "assets":
        return "assets", [
            (r["owner"].strip(), readers.letters(r["asset"]), r["heading"], r["value"]) for r in page["rows"]
        ]
    if page["kind"] == "debts":
        return "debts", [(r["owner"].strip(), readers.letters(r["creditor"]), r["amount"]) for r in page["rows"]]
    return "attached" if page["kind"] in ("statement", "letter") else "other", []


def settled(answers):
    return readers.matching(answers, page_mark) is not None


def agree(answers):
    pages, unsure = [], []
    for number, page in enumerate(answers, 1):
        pair = readers.matching(page, page_mark)
        if pair is None:
            unsure.append(f"page {number}: not read the same way twice")
        chosen = pair or page
        hand = any(p.get("rows") and p.get("handwritten") for p in page)
        pages.append(chosen[0] | ({"handwritten": hand} if chosen[0].get("rows") else {}))
    return pages, unsure


def save(conn, f, assets, debts, problems, read_by):
    networth.save_report(conn, f["filing_id"], assets, debts, problems)
    conn.execute("UPDATE annual_filings SET read_by = ? WHERE filing_id = ?", (read_by, f["filing_id"]))
    conn.commit()


def save_checked(conn, f, entry):
    for status in ("partial", "review"):
        if status in entry:
            conn.execute(
                "UPDATE annual_filings SET status = ?, error = ?, read_by = 'checked' WHERE filing_id = ?",
                (status, entry[status], f["filing_id"]),
            )
            conn.commit()
            return status
    assets, debts = [], []
    if "base" in entry:
        base = conn.execute("SELECT status FROM annual_filings WHERE filing_id = ?", (entry["base"],)).fetchone()
        if base is None or base["status"] != "parsed":
            return "left"
        for table, out in (("annual_assets", assets), ("annual_debts", debts)):
            rows = conn.execute(f"SELECT * FROM {table} WHERE filing_id = ? ORDER BY seq", (entry["base"],))
            out += [tuple(r)[2:] for r in rows]
        for text in entry.get("drop", ()):
            kept = [a for a in assets if text not in f"{a[0]}: {a[1]}"]
            if len(kept) == len(assets):
                raise ValueError(f"{f['filing_id']}: nothing to drop matches {text!r}")
            assets = kept
    assets += [asset_row(*a) for a in entry.get("assets", ())]
    debts += [debt_row(*d) for d in entry.get("debts", ())]
    if "year" in entry:
        conn.execute("UPDATE annual_filings SET report_year = ? WHERE filing_id = ?", (entry["year"], f["filing_id"]))
    save(conn, f, assets, debts, [], "checked")
    return "checked"


def money(mark, marks):
    if mark.startswith("$"):
        dollars = int(mark[1:].replace(",", ""))
        return dollars, dollars, mark
    return marks[mark]


def asset_row(owner, asset, value, account=None):
    printed = re.search(r"\(([A-Z]{1,5}(?:\.[A-Z])?)\)\s*$", asset)
    ticker = printed[1] if printed else None
    return (OWNERS[owner], asset, None, ticker, account, *money(value, VALUES), None, None)


def debt_row(owner, creditor, debt_type, incurred, amount):
    return (OWNERS[owner], creditor, debt_type, incurred, *money(amount, AMOUNTS))


def from_reading(reading, report_type, fixes=None):
    problems, assets, debts = [], [], []
    pages = reading["pages"]
    if fixes is None:
        kinds = {p["kind"] for p in pages}
        if report_type == "amendment":
            problems.append("amendment on paper: say what it changes")
        if "assets" not in kinds:
            problems.append("no Schedule A found")
        if kinds & {"statement", "letter"}:
            problems.append("has statements or a letter attached")
        if any(p.get("rows") and p["handwritten"] for p in pages):
            problems.append("handwritten")
    left = list(fixes or ())
    headings, heading_owner, in_heading = [], "", False
    for number, page in enumerate(pages, 1):
        for r in page.get("rows", ()):
            name = "asset" if page["kind"] == "assets" else "creditor"
            fix = next((x for x in left if x["page"] == number and x["asset"] == r[name]), None)
            if fix:
                left.remove(fix)
                if fix.get("skip"):
                    continue
                r = r | {k: v for k, v in fix.items() if k not in ("page", "asset", "name")}
                r[name] = fix.get("name", r[name])
            owner, text = r["owner"].strip(), re.sub(r"\s+", " ", r[name]).strip()
            if name == "creditor":
                if owner not in OWNERS or r["amount"] not in AMOUNTS:
                    problems.append(f"page {number}: can't read {text!r}")
                else:
                    debts.append(debt_row(owner, text, r["type"], r["incurred"], r["amount"]))
                continue
            if r["heading"]:
                headings = headings + [text] if in_heading else [text]
                heading_owner, in_heading = owner, True
                continue
            in_heading = False
            owner = owner or heading_owner
            if owner not in OWNERS or r["value"] not in VALUES or (r["value"] == "" and not fix):
                problems.append(f"page {number}: can't read {text!r}")
            else:
                assets.append(asset_row(owner, text, r["value"], " ⇒ ".join(headings) or None))
    problems += [f"page {x['page']}: no row {x['asset']!r} to fix" for x in left]
    return assets, debts, problems


def read_page(conn, image, key, model):
    turns, cost = [], 0.0
    for _ in range(4):
        small = image.copy()
        small.thumbnail((1000, 1000))
        answer, c = scans.ask(conn, SORT_PROMPT, small, SORT_SCHEMA, key, model)
        cost += c
        turns.append(answer["top"])
        if answer["top"] == "top":
            break
        image = image.rotate(scans.TURN[answer["top"]], expand=True)
    page = {"kind": answer["kind"], "turns": turns}
    if page["kind"] in READ:
        prompt, schema = READ[page["kind"]]
        answer, c = scans.ask(conn, prompt, image, schema, key, model)
        page |= answer
        cost += c
    return page | {"cost": cost}
