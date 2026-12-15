from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterable, Optional

from .parse import parse

TRADE_FIELDS = [
    "owner",
    "asset",
    "asset_type",
    "ticker",
    "transaction_type",
    "trade_date",
    "notification_date",
    "amount_min",
    "amount_max",
    "filing_status",
    "subholding_of",
    "description",
    "comments",
    "location",
]
HOLDING_FIELDS = [
    "owner",
    "asset",
    "asset_type",
    "ticker",
    "value_min",
    "value_max",
    "income_types",
    "income_min",
    "income_max",
    "subholding_of",
    "location",
    "description",
    "comments",
]
HEADER_FIELDS = ["kind", "filing_id", "filer_name", "state_district", "filing_date", "filing_type", "filing_year"]


def find_pdf(doc_id: str, fixture_dir: Path, extra_dirs: Iterable[Path] = ()) -> Optional[Path]:
    dirs = [fixture_dir / "pdfs"] + [
        Path(d) for d in os.environ.get("HOUSE_DISCLOSURES_PDF_DIRS", "").split(os.pathsep) if d
    ]
    dirs += list(extra_dirs)
    for d in dirs:
        direct = d / f"{doc_id}.pdf"
        if direct.exists():
            return direct
        if d.is_dir():
            hit = next(d.rglob(f"{doc_id}.pdf"), None)
            if hit:
                return hit
    return None


def score(fixture: dict, pdf: Path) -> dict:
    f = parse(pdf).to_dict()
    fields = TRADE_FIELDS if fixture["kind"] == "ptr" else HOLDING_FIELDS
    rows = f["trades"] if fixture["kind"] == "ptr" else f["holdings"]
    tally: dict[str, list[int]] = {}
    misses = []

    def mark(field, ok, where, want, got):
        t = tally.setdefault(field, [0, 0])
        t[0] += ok
        t[1] += 1
        if not ok:
            misses.append({"where": where, "field": field, "expected": want, "got": got})

    for k in HEADER_FIELDS:
        if k in fixture["header"]:
            mark("header." + k, f.get(k) == fixture["header"][k], "header", fixture["header"][k], f.get(k))
    mark("row_count", len(rows) == fixture["row_count"], "rows", fixture["row_count"], len(rows))
    for exp in fixture["rows"]:
        i = exp["index"]
        got = rows[i] if i < len(rows) else {}
        for k in fields:
            if k in exp:
                mark(k, got.get(k) == exp[k], f"row {i}", exp[k], got.get(k))
    for name, n in fixture.get("schedule_counts", {}).items():
        mark("schedule_row_count", len(f["schedules"].get(name, [])) == n, name, n, len(f["schedules"].get(name, [])))
    for name, rows_ in fixture.get("schedules", {}).items():
        got_rows = f["schedules"].get(name, [])
        for exp in rows_:
            got = got_rows[exp["index"]]["cells"] if exp["index"] < len(got_rows) else {}
            mark("schedule_cells", got == exp["cells"], f"{name} row {exp['index']}", exp["cells"], got)
    return {"tally": tally, "misses": misses}


def load_fixtures(fixture_dir: Path) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((fixture_dir / "golden").glob("*.json"))]
