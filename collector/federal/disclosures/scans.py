import base64
import io
import json
import re
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

from core.fetch import fetch
from core.settings import DATA, setting
from federal.disclosures import trades
from federal.disclosures.endpoints import OPENROUTER_CHAT

SOURCE = "openrouter"
MODEL = "anthropic/claude-haiku-5.5"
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
"nothing to report" or "please see the attached". If there are no transactions, return an empty list.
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
check marks, page numbers and the name box."""
TOP_PROMPT = (
    "This is a scanned form that may be sideways. Toward which edge of the image do the tops of the printed letters"
    " point? Answer top if the text reads normally."
)
TURN = {"right": 90, "bottom": 180, "left": 270}


def obj(**props):
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


ROW_SCHEMA = obj(**{f: {"type": "string"} for f in FIELDS})
ROWS_SCHEMA = obj(rows={"type": "array", "items": ROW_SCHEMA}, handwritten={"type": "boolean"})
TOP_SCHEMA = obj(top={"type": "string", "enum": ["top", "right", "bottom", "left"]})


ATTEMPTS = 3


def sync(conn, deadline, budget):
    done = defaultdict(int)
    key, checked = setting("OPENROUTER_API_KEY"), json.loads(CHECKED_FILE.read_text())
    names, cost = ticker_names(conn), 0.0
    todo = conn.execute(
        "SELECT * FROM ptr_filings WHERE status IN ('paper', 'review') AND chamber = 'house' ORDER BY filing_date DESC"
    ).fetchall()
    for f in todo:
        if f["filing_id"] in checked:
            rows, held = check_rows(checked[f["filing_id"]], f["filing_date"])
            save(conn, f, rows, held, "checked", names)
            done["checked"] += 1
            continue
        if f["status"] == "review":
            continue
        if time.time() >= deadline or budget <= 0:
            done["left"] += 1
            continue
        path = DATA / "raw" / "ptr" / str(f["year"]) / f"{f['filing_id']}.scan.json"
        reading = json.loads(path.read_text()) if path.exists() else None
        if reading is None or None in reading["pages"]:
            if not key:
                done["no_key"] += 1
                continue
            try:
                reading, sent, spent = read_filing(conn, f, reading, path, key)
            except IOError as e:
                note_failure(conn, "ptr_filings", f["filing_id"], e)
                done["failed"] += 1
                budget -= 1
                continue
            budget, cost = budget - sent, cost + spent
            done["pages"] += sent
        if any(p["handwritten"] for p in reading["pages"]):
            conn.execute(
                "UPDATE ptr_filings SET status='review', read_by=?, error='handwritten: compare with the page, then"
                " add to scan_checked.json' WHERE filing_id=?",
                (reading["model"], f["filing_id"]),
            )
            conn.commit()
            done["review"] += 1
            continue
        rows, held = check_rows([r for p in reading["pages"] for r in p["rows"]], f["filing_date"])
        save(conn, f, rows, held, reading["model"], names)
        done["read"] += 1
        done["trades"] += len(rows)
        done["rows_held"] += held
    return {**done, "cost": round(cost, 3)}


def note_failure(conn, table, filing_id, error):
    conn.execute(f"UPDATE {table} SET error=? WHERE filing_id=?", (f"{type(error).__name__}: {error}"[:500], filing_id))
    conn.commit()


def read_filing(conn, f, reading, path, key):
    import pypdfium2

    pdf_path = path.with_name(f"{f['filing_id']}.pdf")
    if not pdf_path.exists():
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(fetch(conn, "disclosures-clerk.house.gov", f["source_url"], raw=True))
    doc = pypdfium2.PdfDocument(pdf_path)
    reading = reading or {"filing_id": f["filing_id"], "model": MODEL, "pages": [None] * len(doc)}
    sent, spent = 0, 0.0
    for i, page in enumerate(reading["pages"]):
        if page is None:
            image = doc[i].render(scale=LONG_SIDE / max(doc[i].get_size())).to_pil().convert("L")
            reading["pages"][i] = read_page(conn, image, key)
            sent, spent = sent + 1, spent + reading["pages"][i]["cost"]
            path.write_text(json.dumps(reading))
    return reading, sent, spent


def read_page(conn, image, key):
    turns, cost = [], 0.0
    for _ in range(4):
        small = image.copy()
        small.thumbnail((1000, 1000))
        answer, c = ask(conn, TOP_PROMPT, small, TOP_SCHEMA, key)
        cost += c
        turns.append(answer["top"])
        if answer["top"] == "top":
            break
        image = image.rotate(TURN[answer["top"]], expand=True)
    answer, c = ask(conn, ROWS_PROMPT, image, ROWS_SCHEMA, key)
    return {"rows": answer["rows"], "handwritten": answer["handwritten"], "turns": turns, "cost": cost + c}


def ask(conn, prompt, image, schema, key):
    png = io.BytesIO()
    image.save(png, "PNG")
    url = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()
    body = {
        "model": MODEL,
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
        text = fetch(conn, SOURCE, OPENROUTER_CHAT, body=json.dumps(body), headers=auth, delay=DELAY)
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


def save(conn, f, rows, held, read_by, names):
    for r in rows:
        r["asset_type"], r["ticker"] = identify(r["asset"], names)
    note = f"{held} rows held back: unreadable or impossible date, type or amount" if held else None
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
