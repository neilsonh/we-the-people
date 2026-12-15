from __future__ import annotations

import re
from typing import Optional

from .layout import Span, lines, text_of
from .models import Filing, Holding, Row
from .values import ASSET_TYPES, INCOME_BRACKETS, VALUE_BRACKETS, find_ticker, owner_name, parse_bracket, parse_date

SECTION = re.compile(r"^S ([A-J]):")
ROW_GAP = 19.0
LABELS = {"L": "location", "D": "description", "C": "comments", "S O": "subholding_of", "F S": "filing_status"}
LABEL_RE = re.compile(r"^([A-Z](?: [A-Z])*)\s*:\s*(.*)$")
TYPE_CODE = re.compile(r"\[([A-Z0-9]{2})\]")
FOOTNOTE = "* For the complete list of asset type abbreviations"
VALUE_START = re.compile(r"^(\$|None|Undetermined|Over|Spouse/DC|Not Applicable)", re.I)
SCHEDULE_NAMES = {
    "A": "assets_and_unearned_income",
    "B": "transactions",
    "C": "earned_income",
    "D": "liabilities",
    "E": "positions",
    "F": "agreements",
    "G": "gifts",
    "H": "travel",
    "I": "charity_in_lieu_of_honoraria",
    "J": "compensation_over_5000",
}


class _Table:
    def __init__(self, key: str):
        self.key = key
        self.cols: list[tuple[float, str]] = []
        self.rows: list[dict] = []
        self.value_entries = 0
        self.last_value = ""

    def column(self, x: float) -> str:
        name = self.cols[0][1]
        for cx, cname in self.cols:
            if x >= cx - 4:
                name = cname
        return name


def _is_header(line: list[Span]) -> bool:
    return all(s.bold and not s.small_caps for s in line) and line[0].size < 11


def _is_group_label(line: list[Span]) -> bool:
    return _is_header(line) and max(s.size for s in line) < 9.0


def parse_annual(pages: list[list[Span]], filing: Filing) -> Filing:
    tables: list[_Table] = []
    table: Optional[_Table] = None
    row: Optional[dict] = None
    header_y = None
    last_y = None
    in_footnote = False
    repeat_header = False
    for pno, spans in enumerate(pages, start=1):
        first_on_page = True
        header_y = None
        for line in lines(spans):
            text = text_of(line)
            first = line[0]
            if text.startswith("Filing ID #"):
                continue
            if first.small_caps and first.bold:
                m = SECTION.match(first.text)
                table = _Table(m.group(1)) if m else None
                in_footnote = False
                if table:
                    tables.append(table)
                row = None
                header_y = None
                continue
            if table is None:
                continue
            if text.startswith(FOOTNOTE) or (text.startswith("* ") and "details available" in text):
                row = None
                in_footnote = True
                continue
            if in_footnote:
                continue
            if _is_group_label(line):
                continue
            if _is_header(line):
                in_footnote = False
                if header_y is not None and 0 < line[0].y - header_y < 14 and table.cols:
                    if repeat_header:
                        header_y = line[0].y
                        continue
                    for s in line:
                        i = max((k for k, (cx, _) in enumerate(table.cols) if s.x >= cx - 4), default=0)
                        table.cols[i] = (table.cols[i][0], table.cols[i][1] + " " + s.text)
                else:
                    repeat_header = bool(table.cols)
                    new_cols = [(s.x, s.text) for s in line]
                    if not table.cols or len(new_cols) >= len(table.cols) or table.rows:
                        table.cols = new_cols if not table.rows and not table.cols else _merge(table.cols, new_cols)
                header_y = line[0].y
                continue
            if text in ("None disclosed.",):
                continue
            if not table.cols:
                filing.warnings.append(
                    f"schedule {table.key}: text before a column header on page {pno}: {text[:60]!r}"
                )
                continue
            label = LABEL_RE.match(first.text) if first.small_caps else None
            gap = (line[0].y - last_y) if (last_y is not None and not first_on_page) else None
            last_y = line[0].y
            if label:
                if row is None:
                    filing.warnings.append(f"schedule {table.key}: label before any row on page {pno}")
                    continue
                key = LABELS.get(label.group(1), "label_" + label.group(1).replace(" ", ""))
                row["_field"] = key
                rest = " ".join([label.group(2)] + [s.text for s in line[1:]]).strip()
                row["fields"].setdefault(key, [])
                if rest:
                    row["fields"][key].append(rest)
                first_on_page = False
                continue
            cells: dict[str, list[str]] = {}
            for s in line:
                cells.setdefault(table.column(s.x), []).append(s.text)
            vc = _value_col(table)
            if vc and cells.get(vc) and first.size >= 9.0:
                v = " ".join(cells[vc])
                if VALUE_START.match(v) and not table.last_value.rstrip().endswith(("-", "Over")):
                    table.value_entries += 1
                table.last_value = v
            if row is not None and row.get("_field") and (gap is None or gap < ROW_GAP) and first.size < 9.0:
                row["fields"][row["_field"]].append(text)
            elif (
                row is None or (gap is not None and gap >= ROW_GAP) or (gap is None and _starts_row(table, row, cells))
            ):
                row = {"page": pno, "cells": {}, "fields": {}, "_field": None}
                table.rows.append(row)
                _add(row, cells)
            else:
                _add(row, cells)
            first_on_page = False
    for t in tables:
        name = SCHEDULE_NAMES.get(t.key, t.key)
        out = []
        for r in t.rows:
            cells = {k: " ".join(v).strip() for k, v in r["cells"].items()}
            cells.update({k: " ".join(v).strip() for k, v in r["fields"].items()})
            out.append(Row(schedule=t.key, page=r["page"], cells=cells, warnings=_row_warnings(t.key, cells, filing)))
        filing.schedules[name] = out
        if t.key == "A":
            filing.holdings = [_holding(r, t) for r in out]
            filing.expected_rows = t.value_entries
    if "A" not in {t.key for t in tables}:
        filing.warnings.append("no Schedule A table found")
    return filing


LIABILITY_BRACKETS = [(10_000, 15_000)] + VALUE_BRACKETS[2:]


def _row_warnings(key: str, cells: dict, filing: Filing) -> list[str]:
    w = []
    if key == "B":
        amount = cells.get("Amount", "")
        _, _, bad = parse_bracket(amount)
        if bad:
            w.append(f"amount {bad}: {amount!r}")
        when = cells.get("Date", "")
        iso, bad = parse_date(when)
        if bad and when and not re.search(r"\d", when):
            w.append(f"transaction date given as text: {when!r}")
        elif bad:
            w.append(f"transaction date {bad}: {when!r}")
        elif filing.filing_year and not (filing.filing_year - 1 <= int(iso[:4]) <= filing.filing_year + 1):
            w.append(f"transaction date outside the report year: {iso}")
        if not cells.get("Asset"):
            w.append("empty asset name")
    if (
        len([k for k in cells if k not in ("location", "description", "comments")]) == 1
        and len(next(iter(cells.values()), "").split()) > 6
        and key in "ABD"
    ):
        w.append("row drawn as one text run in the PDF; columns could not be separated by position")
        return w
    if key == "D":
        amount = next((v for k, v in cells.items() if k.startswith("Amount")), "")
        _, _, bad = parse_bracket(amount, brackets=LIABILITY_BRACKETS)
        if bad:
            w.append(f"amount {bad}: {amount!r}")
    return w


def _merge(old, new):
    if len(old) == len(new):
        return [(nx, oname) for (_, oname), (nx, _) in zip(old, new)]
    return old


def _add(row, cells):
    for k, v in cells.items():
        row["cells"].setdefault(k, []).extend(v)


def _value_col(table: _Table) -> Optional[str]:
    return next((n for _, n in table.cols if n.startswith("Value of Asset")), None)


def _starts_row(table: _Table, row, cells) -> bool:
    vc = _value_col(table)
    if vc:
        value = " ".join(cells.get(vc, []))
        prev = " ".join(row["cells"].get(vc, [])) if row else ""
        if value and VALUE_START.match(value) and not prev.rstrip().endswith(("-", "Over")):
            return True
        return False
    if table.key == "B":
        return any(k.startswith("Date") for k in cells)
    dangling = row and any(" ".join(v).rstrip().endswith("-") for v in row["cells"].values())
    return len(cells) >= 2 and not dangling


def _holding(r: Row, table: _Table) -> Holding:
    c = r.cells

    def col(test):
        name = next((n for _, n in table.cols if test(n)), None)
        return c.get(name, "") if name else ""

    warnings: list[str] = []
    asset_text = col(lambda n: n.startswith("Asset"))
    owner_code = col(lambda n: n.startswith("Owner"))
    value_text = col(lambda n: n.startswith("Value"))
    income_types_text = col(lambda n: n.startswith("Income Type"))
    income_text = col(lambda n: n.strip() == "Income" or n.startswith("Income Amount"))

    codes = list(TYPE_CODE.finditer(asset_text))
    asset_type = None
    if codes:
        last = codes[-1]
        asset_type = last.group(1)
        after = asset_text[last.end() :].strip()
        if after:
            warnings.append(f"text after asset type code: {after!r}")
        asset_text = (asset_text[: last.start()] + " " + after).strip()
        if asset_type not in ASSET_TYPES:
            warnings.append(f"unknown asset type code {asset_type}")
    parent = None
    if "⇒" in asset_text:
        parts = [p.strip() for p in asset_text.split("⇒")]
        parent, asset_text = " ⇒ ".join(parts[:-1]), parts[-1]
    asset = " ".join(asset_text.split())
    if not asset:
        warnings.append("empty asset name")
    owner = owner_name(owner_code)
    if owner is None:
        warnings.append(f"unknown owner code {owner_code!r}")
    vlo, vhi, w = parse_bracket(value_text)
    if w and value_text.strip().lower() != "undetermined":
        warnings.append(f"value {w}: {value_text!r}")
    ilo, ihi, w = (
        parse_bracket(income_text, brackets=INCOME_BRACKETS, allow_exact=True) if income_text else (None, None, None)
    )
    if w:
        warnings.append(f"income {w}: {income_text!r}")
    types = [t.strip() for t in re.split(r",\s*", income_types_text) if t.strip()]
    return Holding(
        owner=owner,
        asset=asset,
        asset_type=asset_type,
        ticker=find_ticker(asset),
        value_min=vlo,
        value_max=vhi,
        value_text=value_text,
        income_types=types,
        income_min=ilo,
        income_max=ihi,
        income_text=income_text,
        page=r.page,
        description=c.get("description"),
        comments=c.get("comments"),
        location=c.get("location"),
        subholding_of=parent or c.get("subholding_of"),
        warnings=warnings,
    )
