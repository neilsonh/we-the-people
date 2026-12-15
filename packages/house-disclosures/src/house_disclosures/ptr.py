from __future__ import annotations

import re
from typing import Optional

from .layout import Span, lines, text_of
from .models import Filing, Trade
from .values import ASSET_TYPES, TRANSACTION_TYPES, find_ticker, owner_name, parse_bracket, parse_date

COLUMNS = ["id", "owner", "asset", "tx", "date", "notified", "amount", "cap"]
HEADER_WORDS = {
    "ID": "id",
    "Owner": "owner",
    "Asset": "asset",
    "Transaction": "tx",
    "Notification": "notified",
    "Amount": "amount",
    "Cap.": "cap",
}
DEFAULT_X = {"id": 25, "owner": 65, "asset": 104, "tx": 261, "date": 326, "notified": 381, "amount": 446, "cap": 525}
LABELS = {"F S": "filing_status", "S O": "subholding_of", "D": "description", "L": "location", "C": "comments"}
LABEL_RE = re.compile(r"^([A-Z](?: [A-Z])*)\s*:\s*(.*)$")
TX_RE = re.compile(r"^(S \(partial\)|P|S|E)$")
DATE_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")
TYPE_CODE = re.compile(r"\[([A-Z0-9]{2})\]")
FOOTNOTE = "* For the complete list of asset type abbreviations"
OLD_TRADE_YEARS = 3
CAP_YES = {"YES", "Y", "X", "\u2713", "\u2714", "\u2611"}
CAP_NO = {"NO", "N"}


def _cap_gains(text: str, warnings: list[str]) -> Optional[bool]:
    if not text:
        return None
    key = text.strip().upper()
    if key in CAP_YES:
        return True
    if key in CAP_NO:
        return False
    warnings.append(f"unrecognised capital-gains cell: {text!r}")
    return None


def _header_columns(line: list[Span]) -> Optional[dict]:
    found = {HEADER_WORDS[s.text]: s.x for s in line if s.bold and s.text in HEADER_WORDS}
    if not {"owner", "asset", "tx"} <= found.keys():
        return None
    dates = [s.x for s in line if s.bold and s.text == "Date" and s.x > found["tx"]]
    cols = dict(DEFAULT_X)
    shift = found["asset"] - DEFAULT_X["asset"]
    cols.update({k: v + shift for k, v in DEFAULT_X.items()})
    cols.update(found)
    if dates:
        cols["date"] = dates[0]
    return cols


def _column(x: float, cols: dict) -> str:
    name = "id"
    for key in COLUMNS:
        if x >= cols[key] - 4:
            name = key
    return name


def _cells(line: list[Span], cols: dict) -> dict[str, list[Span]]:
    out: dict[str, list[Span]] = {k: [] for k in COLUMNS}
    for s in line:
        out[_column(s.x, cols)].append(s)
    return out


class _Row:
    def __init__(self, page: int):
        self.page = page
        self.parts: dict[str, list[str]] = {k: [] for k in COLUMNS}
        self.fields: dict[str, list[str]] = {}
        self.field: Optional[str] = None

    def add_cells(self, cells):
        for k, spans in cells.items():
            if spans:
                self.parts[k].append(text_of(spans))

    def add_field_text(self, text):
        self.fields.setdefault(self.field, []).append(text)


def parse_ptr(pages: list[list[Span]], filing: Filing) -> Filing:
    cols: Optional[dict] = None
    rows: list[_Row] = []
    row: Optional[_Row] = None
    in_table = done = False
    for pno, spans in enumerate(pages, start=1):
        if done:
            break
        for line in lines(spans):
            text = text_of(line)
            if text.startswith("Filing ID #"):
                continue
            header = _header_columns(line)
            if header:
                cols, in_table = header, True
                continue
            if not in_table:
                continue
            if text.startswith(FOOTNOTE):
                done = True
                break
            if all(s.bold for s in line):
                continue
            cells = _cells(line, cols)
            tx = text_of(cells["tx"])
            first = line[0]
            label = LABEL_RE.match(first.text) if first.small_caps else None
            if TX_RE.match(tx) and DATE_RE.match(text_of(cells["date"])):
                row = _Row(pno)
                rows.append(row)
                row.add_cells(cells)
            elif row is None:
                filing.warnings.append(f"text before first row on page {pno}: {text[:60]!r}")
            elif label and label.group(1) in LABELS:
                row.field = LABELS[label.group(1)]
                rest = " ".join([label.group(2)] + [s.text for s in line[1:]]).strip()
                row.fields.setdefault(row.field, [])
                if rest:
                    row.add_field_text(rest)
            elif first.small_caps:
                row.field = "unknown_label"
                row.add_field_text(text)
            elif row.field:
                row.add_field_text(text)
            else:
                row.add_cells(cells)
    if cols is None:
        filing.warnings.append("no transaction table header found")
    filing.expected_rows = sum(1 for spans in pages for s in spans if s.small_caps and s.text.startswith("F S:"))
    filing.trades = [_trade(r, filing) for r in rows]
    return filing


def _trade(r: _Row, filing: Filing) -> Trade:
    warnings: list[str] = []
    asset_text = " ".join(r.parts["asset"]).strip()
    codes = list(TYPE_CODE.finditer(asset_text))
    asset_type = None
    if codes:
        last = codes[-1]
        asset_type = last.group(1)
        after = asset_text[last.end() :].strip()
        if after:
            warnings.append(f"text after asset type code: {after!r}")
        asset = (asset_text[: last.start()] + " " + after).strip()
        if asset_type not in ASSET_TYPES:
            warnings.append(f"unknown asset type code {asset_type}")
    else:
        asset = asset_text
        warnings.append("no asset type code")
    asset = " ".join(asset.split())
    if not asset:
        warnings.append("empty asset name")

    owner_code = " ".join(r.parts["owner"]).strip()
    owner = owner_name(owner_code)
    if owner is None:
        warnings.append(f"unknown owner code {owner_code!r}")

    tx_text = " ".join(r.parts["tx"]).strip()
    tx = TRANSACTION_TYPES.get(tx_text)

    trade_date, w = parse_date(" ".join(r.parts["date"]))
    if w:
        warnings.append(f"trade date {w}: {' '.join(r.parts['date'])!r}")
    notified, w = parse_date(" ".join(r.parts["notified"]))
    if w:
        warnings.append(f"notification date {w}: {' '.join(r.parts['notified'])!r}")

    amount_text = " ".join(r.parts["amount"]).strip()
    lo, hi, w = parse_bracket(amount_text)
    if w:
        warnings.append(f"amount {w}: {amount_text!r}")
    cap_gains = _cap_gains(" ".join(r.parts["cap"]).strip(), warnings)

    if trade_date and notified and notified < trade_date:
        warnings.append("notification date before trade date")
    if filing.filing_date:
        if trade_date and trade_date > filing.filing_date:
            warnings.append("trade date after filing date")
        if notified and notified > filing.filing_date:
            warnings.append("notification date after filing date")
        if trade_date and int(filing.filing_date[:4]) - int(trade_date[:4]) > OLD_TRADE_YEARS:
            warnings.append(f"trade date more than {OLD_TRADE_YEARS} years before filing")

    fields = {k: " ".join(v).strip() or None for k, v in r.fields.items()}
    if "unknown_label" in fields:
        warnings.append(f"unrecognised sub-field: {fields['unknown_label']!r}")
    status = fields.get("filing_status")
    return Trade(
        owner=owner,
        asset=asset,
        asset_type=asset_type,
        ticker=find_ticker(asset),
        transaction_type=tx,
        trade_date=trade_date,
        notification_date=notified,
        amount_min=lo,
        amount_max=hi,
        amount_text=amount_text,
        page=r.page,
        filing_status=status,
        description=fields.get("description"),
        comments=fields.get("comments"),
        subholding_of=fields.get("subholding_of"),
        location=fields.get("location"),
        cap_gains_over_200=cap_gains,
        warnings=warnings,
    )
