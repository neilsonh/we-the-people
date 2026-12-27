import base64
import io
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from core.fetch import fetch
from core.settings import DATA, setting
from federal.disclosures import readers, trades
from federal.disclosures.endpoints import OPENROUTER_CHAT

CHECKED_FILE = Path(__file__).resolve().parent / "scan_checked.json"
DELAY = (0.2, 0.6)
LONG_SIDE = 2060

TYPES = {"P": "purchase", "S": "sale", "SP": "sale_partial", "E": "exchange"}
AMOUNTS = {
    "A": (1001, 15000),
    "B": (15001, 50000),
    "C": (50001, 100000),
    "D": (100001, 250000),
    "E": (250001, 500000),
    "F": (500001, 1000000),
    "G": (1000001, 5000000),
    "H": (5000001, 25000000),
    "I": (25000001, 50000000),
    "J": (50000001, None),
    "K": (1000001, None),
}
FIELDS = ("owner", "asset", "type", "date", "notified", "amount")
ROWS_PROMPT = """This is one page of a US House Periodic Transaction Report. List every transaction row, top to bottom.
Skip the printed "Example: Mega Corp" row, section or account heading rows that have no date, and statements such as \
"nothing to report" or "please see the attached". Skip lines left blank, even if a date is printed in the notified \
column. If there are no transactions, return an empty list.
- owner: SP, DC or JT exactly as in the left column, or "" if blank.
- asset: the full asset name as printed, joining wrapped lines. Ditto marks repeat the name above.
- type: which type column is marked: P (purchase), S (sale), SP (partial sale), E (exchange).
- date and notified: MM/DD/YY. A date printed like 4-Feb-25 is February 4: write 02/04/25. In the notified column, \
"same" means the row's own date and ditto marks repeat the date above.
- amount: the letter of the marked amount column, counting amount columns from the left: A $1,001-$15,000; \
B $15,001-$50,000; C $50,001-$100,000; D $100,001-$250,000; E $250,001-$500,000; F $500,001-$1,000,000; \
G $1,000,001-$5,000,000; H $5,000,001-$25,000,000; I $25,000,001-$50,000,000; J over $50,000,000; \
K spouse/dependent over $1,000,000.
Follow each row carefully across to its marks. If a field cannot be read, use "?". Never guess.
handwritten: true if any asset name or date in the transaction rows is written by hand. Ignore stamps, signatures, \
check marks, page numbers and the name box.
amendment: true if the Amendment box is marked or a date is filled in for the report being amended."""
TOP_PROMPT = (
    "This is a scanned form that may be sideways. Toward which edge of the image do the tops of the printed letters"
    " point? Answer top if the text reads normally."
)
TURN = {"right": 90, "bottom": 180, "left": 270}


def obj(**props):
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


ROW_SCHEMA = obj(**{f: {"type": "string"} for f in FIELDS})
ROWS_SCHEMA = obj(
    rows={"type": "array", "items": ROW_SCHEMA}, handwritten={"type": "boolean"}, amendment={"type": "boolean"}
)
TOP_SCHEMA = obj(top={"type": "string", "enum": ["top", "right", "bottom", "left"]})


ATTEMPTS = 3


def sync(conn, deadline, budget, recheck=False):
    done = defaultdict(int)
    key, checked = setting("OPENROUTER_API_KEY"), json.loads(CHECKED_FILE.read_text())
    if key:
        readers.forget_old_keys(conn, key)
    names, allowance = ticker_names(conn), readers.Allowance(key, deadline, budget)
    todo = conn.execute(
        "SELECT * FROM ptr_filings WHERE chamber = 'house' AND (status = 'paper'"
        " OR (status = 'review' AND (read_by IS NULL OR read_by NOT LIKE '%+%'))"
        " OR (status = 'review' AND filing_id = ANY(?))"
        " OR (? AND status IN ('parsed', 'no_trades_found') AND read_by = ?)) ORDER BY filing_date, filing_id",
        (list(checked), recheck, readers.READERS[0]),
    ).fetchall()
    for f in todo:
        if f["filing_id"] in checked:
            rows, held = check_rows(checked[f["filing_id"]], f["filing_date"])
            save(conn, f, rows, held, "checked", names)
            done["checked"] += 1
            continue
        folder = DATA / "raw" / "ptr" / str(f["year"])
        try:
            answers, read_by = readers.gather(
                folder,
                f["filing_id"],
                Images(conn, "disclosures-clerk.house.gov", f, folder),
                lambda image, model: read_page(conn, image, key, model),
                settled,
                allowance,
            )
        except readers.OutOfTime:
            done["left" if key else "no_key"] += 1
            continue
        except IOError as e:
            note_failure(conn, "ptr_filings", f["filing_id"], e)
            done["failed"] += 1
            continue
        rows, held, problem = decide(answers, f["filing_date"])
        copy, exact = (None, False) if problem else already_reported(conn, f, rows)
        if copy and (len(rows) == 1 or not exact):
            problem = f"may repeat report {copy}"
        if problem:
            hold(conn, f, problem, read_by)
            done["review"] += 1
            continue
        if copy:
            rows = []
        save(conn, f, rows, held, read_by, names, f"same trades as report {copy}" if copy else None)
        done["read"] += 1
        done["trades"] += len(rows)
        done["rows_held"] += held
    return {**done, "pages": allowance.sent, "cost": round(allowance.cost, 3)}


def note_failure(conn, table, filing_id, error):
    conn.execute(f"UPDATE {table} SET error=? WHERE filing_id=?", (f"{type(error).__name__}: {error}"[:500], filing_id))
    conn.commit()


def hold(conn, f, problem, read_by):
    conn.execute("DELETE FROM stock_trades WHERE filing_id=?", (f["filing_id"],))
    conn.execute(
        "UPDATE ptr_filings SET status='review', trades=NULL, read_by=?, error=? WHERE filing_id=?",
        (read_by, f"{problem}: compare with the page, then add to scan_checked.json", f["filing_id"]),
    )
    conn.commit()


def blank(row):
    return not row["asset"].strip() and all(row[k].strip() in ("", "?") for k in ("type", "date", "amount"))


def filled(page):
    return [r for r in page["rows"] if not blank(r)]


def row_mark(row):
    return row["owner"].strip(), row["type"], day(row["date"]), row["amount"], readers.letters(row["asset"])


def page_mark(page):
    return [row_mark(r) for r in filled(page)]


def settled(answers):
    return readers.matching(answers, page_mark) is not None


def decide(answers, filing_date):
    rows, unsure = [], 0
    for page in answers:
        pair = readers.matching(page, page_mark)
        if pair:
            both = zip(filled(pair[0]), filled(pair[1]), strict=True)
            rows += [a if day(a["notified"]) == day(b["notified"]) else a | {"notified": "?"} for a, b in both]
        else:
            kept, missing = readers.seen_twice([filled(p) for p in page], row_mark)
            rows, unsure = rows + kept, unsure + missing
    good, held = check_rows(rows, filing_date)
    held += unsure
    pages = [p for page in answers for p in page]
    if any(p.get("amendment") for p in pages):
        return good, held, "amendment on paper"
    if held and any(p.get("handwritten") for p in pages):
        return good, held, "handwritten and not read the same way twice"
    if held and not good:
        return good, held, "not read the same way twice"
    return good, held, None


def already_reported(conn, f, rows):
    if not rows or not f["bioguide_id"]:
        return None, False
    numbers = lambda t: (t["transaction_type"], t["trade_date"], t["amount_min"])
    named = lambda t: (t["owner"], readers.letters(t["asset"]), *numbers(t))
    reports = defaultdict(list)
    for t in conn.execute(
        "SELECT t.* FROM stock_trades t JOIN ptr_filings f USING (filing_id)"
        " WHERE t.bioguide_id = ? AND t.filing_id <> ? AND (f.filing_date, f.filing_id) < (?, ?)",
        (f["bioguide_id"], f["filing_id"], f["filing_date"], f["filing_id"]),
    ):
        reports[t["filing_id"]].append(t)
    for mark, exact in ((named, True), (numbers, False)):
        new = Counter(map(mark, rows))
        for filing_id, old in sorted(reports.items()):
            if new <= Counter(map(mark, old)):
                return filing_id, exact
    return None, False


class Images:
    def __init__(self, conn, source, f, folder):
        self.conn, self.source, self.f, self.folder, self.doc = conn, source, f, folder, None

    def open(self):
        import pypdfium2

        if self.doc is None:
            path = self.folder / f"{self.f['filing_id']}.pdf"
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(fetch(self.conn, self.source, self.f["source_url"], raw=True))
            self.doc = pypdfium2.PdfDocument(path)
        return self.doc

    def count(self):
        return len(self.open())

    def page(self, i):
        page = self.open()[i]
        return page.render(scale=LONG_SIDE / max(page.get_size())).to_pil().convert("L")


def read_page(conn, image, key, model):
    turns, cost = [], 0.0
    for _ in range(4):
        small = image.copy()
        small.thumbnail((1000, 1000))
        answer, c = ask(conn, TOP_PROMPT, small, TOP_SCHEMA, key, model)
        cost += c
        turns.append(answer["top"])
        if answer["top"] == "top":
            break
        image = image.rotate(TURN[answer["top"]], expand=True)
    answer, c = ask(conn, ROWS_PROMPT, image, ROWS_SCHEMA, key, model)
    return answer | {"turns": turns, "cost": cost + c}


def ask(conn, prompt, image, schema, key, model):
    png = io.BytesIO()
    image.save(png, "PNG")
    url = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()
    body = {
        "model": model,
        "max_tokens": 16000,
        "usage": {"include": True},
        "provider": {"data_collection": "deny", "require_parameters": True},
        "response_format": {"type": "json_schema", "json_schema": {"name": "page", "strict": True, "schema": schema}},
        "messages": [
            {
                "role": "user",
                "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": url}}],
            }
        ],
    }
    auth = {"Authorization": f"Bearer {key}"}
    spent, problem = 0.0, None
    for _ in range(ATTEMPTS):
        text = fetch(conn, readers.source(key), OPENROUTER_CHAT, body=json.dumps(body), headers=auth, delay=DELAY)
        try:
            reply = json.loads(text)
        except ValueError:
            problem = f"openrouter: reply is not JSON: {text[:120]!r}"
            continue
        spent += (reply.get("usage") or {}).get("cost") or 0.0
        if not reply.get("choices"):
            raise IOError(f"openrouter: {str(reply.get('error'))[:200]}")
        if reply["choices"][0].get("finish_reason") == "length":
            raise IOError("openrouter: answer cut off")
        content = reply["choices"][0]["message"]["content"]
        try:
            return json.loads(content), spent
        except (TypeError, ValueError):
            problem = f"openrouter: answer is not JSON: {str(content)[:120]!r}"
    raise IOError(f"{problem} ({ATTEMPTS} tries)")


def day(text):
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](?:20)?(\d\d)", (text or "").strip())
    try:
        return date(2000 + int(m[3]), int(m[1]), int(m[2])) if m else None
    except ValueError:
        return None


def check_rows(rows, filing_date):
    good, held = [], 0
    for r in rows:
        traded, notified = day(r["date"]), day(r["notified"])
        owner = r["owner"].strip()
        if (
            not traded
            or not trades.plausible(traded.isoformat(), filing_date)
            or r["type"] not in TYPES
            or r["amount"] not in AMOUNTS
            or owner not in ("", "SP", "DC", "JT")
            or not r["asset"].strip(" ?")
        ):
            held += 1
            continue
        low, high = AMOUNTS[r["amount"]]
        good.append(
            {
                "owner": owner or None,
                "asset": re.sub(r"\s+", " ", r["asset"]).strip(),
                "asset_type": None,
                "ticker": None,
                "transaction_type": TYPES[r["type"]],
                "trade_date": traded.isoformat(),
                "notified_date": notified.isoformat() if notified else None,
                "amount_min": low,
                "amount_max": high,
            }
        )
        trades.check_dates(good[-1], filing_date)
    return good, held


def save(conn, f, rows, held, read_by, names, note=None):
    for r in rows:
        r["asset_type"], r["ticker"] = identify(r["asset"], names)
    if held:
        note = f"{held} rows held back: unreadable, impossible or not read the same way twice"
    trades.save_trades(conn, f["filing_id"], rows, note)
    conn.execute("UPDATE ptr_filings SET read_by=? WHERE filing_id=?", (read_by, f["filing_id"]))
    conn.commit()


FILLER = set(
    "INC INCORPORATED CORP CORPORATION CO COMPANY COMPANIES LTD LIMITED PLC LLC LP NV SA AG SE THE AND OF CMN COM COMMON"
    " STOCK STOCKS SHARES SHARE SHS ORD ORDINARY NEW REG REGISTERED HOLDING HOLDINGS HLDGS HLDG GROUP GRP DELAWARE".split()
)
SHARE_CLASS = re.compile(r"\b(?:CLASS|CL|SERIES)\s+([A-C])\b")
OPTION = re.compile(r"^(CALL|PUT)\b|\b(CALL|PUT) OPTION", re.I)
NOT_SHARES = re.compile(
    r"LINKED TO|%|\b(NOTES?|BONDS?|BILLS?|PFD|PREFERRED|PERPETUAL|HYBRID|DUE|MATUR\w*|WARRANTS?|RIGHTS)\b|\d/\d", re.I
)


def name_key(asset):
    text = re.sub(r"\([^)]*\)", " ", asset.upper().replace("&", " AND "))
    text = re.sub(r"(?<=\w)\.(?=\w\b)|['’]", "", text)
    text = re.sub(r"[^A-Z0-9]+", " ", text).replace("CAPITAL STOCK", " ")
    share_class = SHARE_CLASS.search(text)
    words = [w for w in SHARE_CLASS.sub(" ", text).split() if w not in FILLER]
    return " ".join(words), share_class[1] if share_class else ""


def ticker_names(conn):
    names = defaultdict(set)
    for r in conn.execute(
        "SELECT DISTINCT t.asset, t.ticker FROM stock_trades t JOIN ptr_filings f USING (filing_id)"
        " WHERE t.ticker IS NOT NULL AND COALESCE(t.asset_type, 'ST') IN ('ST', 'EF') AND f.read_by IS NULL"
    ):
        if NOT_SHARES.search(r["asset"]):
            continue
        name, share_class = name_key(r["asset"])
        if name:
            names[name, share_class].add(r["ticker"])
            names[name, None].add(r["ticker"])
    return dict(names)


def identify(asset, names):
    if OPTION.search(asset):
        return "OP", None
    printed = re.search(r"\(([A-Z]{1,5}(?:\.[A-Z])?)\)\s*$|\s-\s([A-Z]{2,5})$", asset)
    if printed:
        return "ST", printed[1] or printed[2]
    if NOT_SHARES.search(asset):
        return None, None
    name, share_class = name_key(asset)
    for key in ((name, share_class), (name, None)):
        found = names.get(key, ())
        if len(found) == 1:
            return "ST", next(iter(found))
        if found:
            break
    return None, None
