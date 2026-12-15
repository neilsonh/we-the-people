from __future__ import annotations

import collections
import re
import time
import traceback
from pathlib import Path
from typing import Iterable

from .models import Filing
from .parse import parse
from .values import INCOME_BRACKETS, SPOUSE_OVER_1M, VALUE_BRACKETS

CHECKS = ["parsed", "row_count", "amounts", "dates", "asset_names", "owners", "other_warnings"]
FLAGGED = re.compile(r"date before|date after|years before filing|exact figure|given as text|outside the report year")
STRAY = re.compile(
    r"^(Filing Status|Subholding Of|Description|Comments|Location)\s*:|\$[\d,]+\s*-\s*(\$|$)|"
    r"Filing ID #|\b\d\d/\d\d/\d{4}\s+\d\d/\d\d/\d{4}\b"
)
OWNER_PREFIX = re.compile(r"^(SP|JT|DC)\s")


def _valid_value(lo, hi):
    return (lo, hi) in VALUE_BRACKETS or (lo, hi) == SPOUSE_OVER_1M or (lo, hi) == (0, 0)


def check_filing(f: Filing) -> dict[str, list[str]]:
    out = {c: [] for c in CHECKS}
    if f.kind == "paper":
        out["parsed"].append("paper filing (scanned, OCR path only)")
        return out
    if f.kind not in ("ptr", "annual"):
        out["parsed"].append(f"kind={f.kind}: " + "; ".join(f.warnings))
        return out
    rows = f.trades if f.kind == "ptr" else f.holdings
    if f.expected_rows is None:
        out["row_count"].append("no independent row count")
    elif len(rows) != f.expected_rows:
        out["row_count"].append(f"parsed {len(rows)} rows, filing shows {f.expected_rows}")
    if not f.filing_date:
        out["dates"].append("no filing date")
    for w in f.warnings:
        out["parsed" if "table" in w or "layout" in w else "other_warnings"].append(w)
    for i, r in enumerate(rows):
        where = f"row {i + 1} (p{r.page})"
        if f.kind == "ptr":
            if not _valid_value(r.amount_min, r.amount_max) and not any(FLAGGED.search(w) for w in r.warnings):
                out["amounts"].append(f"{where}: amount {r.amount_text!r}")
            if r.transaction_type is None:
                out["parsed"].append(f"{where}: no transaction type")
        else:
            if not _valid_value(r.value_min, r.value_max) and r.value_text.strip().lower() not in ("", "undetermined"):
                out["amounts"].append(f"{where}: value {r.value_text!r}")
            if (
                r.income_text
                and r.income_min is not None
                and r.income_min != r.income_max
                and (r.income_min, r.income_max) not in INCOME_BRACKETS + [(0, 0), SPOUSE_OVER_1M]
            ):
                out["amounts"].append(f"{where}: income {r.income_text!r}")
        if not r.asset.strip():
            out["asset_names"].append(f"{where}: empty asset name")
        elif STRAY.search(r.asset) or (f.kind == "ptr" and OWNER_PREFIX.match(r.asset)):
            out["asset_names"].append(f"{where}: suspicious asset name {r.asset[:80]!r}")
        if r.owner not in ("self", "spouse", "joint", "dependent"):
            out["owners"].append(f"{where}: owner {r.owner!r}")
        for w in r.warnings:
            if FLAGGED.search(w):
                continue
            if "date" in w:
                out["dates"].append(f"{where}: {w}")
            elif w.startswith(("amount", "value", "income")):
                if not out["amounts"] or not out["amounts"][-1].startswith(where):
                    out["amounts"].append(f"{where}: {w}")
            elif "asset" in w:
                out["asset_names"].append(f"{where}: {w}")
            elif "owner" in w:
                pass
            else:
                out["other_warnings"].append(f"{where}: {w}")
    for name, rows_ in f.schedules.items():
        if name == "assets_and_unearned_income":
            continue
        for i, r in enumerate(rows_):
            for w in r.warnings:
                if FLAGGED.search(w):
                    continue
                bucket = (
                    "dates"
                    if "date" in w
                    else "amounts"
                    if "amount" in w
                    else "asset_names"
                    if "asset" in w
                    else "other_warnings"
                )
                out[bucket].append(f"schedule {r.schedule} row {i + 1} (p{r.page}): {w}")
    return out


def flagged(f: Filing) -> list[str]:
    rows = f.trades if f.kind == "ptr" else f.holdings + [r for rs in f.schedules.values() for r in rs]
    return [w for r in rows for w in r.warnings if FLAGGED.search(w)]


def iter_pdfs(folders: Iterable[Path]) -> list[Path]:
    files: list[Path] = []
    for folder in folders:
        folder = Path(folder)
        files += [folder] if folder.is_file() else sorted(folder.rglob("*.pdf"))
    return files


def run(folders: Iterable[Path], ocr: bool = False, progress=None) -> dict:
    files = iter_pdfs(folders)
    results = []
    start = time.time()
    for n, path in enumerate(files, 1):
        try:
            f = parse(path, ocr=ocr)
            problems = check_filing(f)
            rows = len(f.trades) + len(f.holdings)
            kind = f.kind
            flags = flagged(f)
        except Exception as e:
            problems = {c: [] for c in CHECKS}
            problems["parsed"].append(
                f"crash: {type(e).__name__}: {e} @ {traceback.format_tb(e.__traceback__)[-1].strip()}"
            )
            rows, kind, flags = 0, "crash", []
        results.append(
            {
                "file": str(path),
                "kind": kind,
                "rows": rows,
                "failures": {k: v for k, v in problems.items() if v},
                "flagged": flags,
            }
        )
        if progress and n % 50 == 0:
            progress(f"{n}/{len(files)}")
    return summarise(results, time.time() - start)


def summarise(results: list[dict], seconds: float = 0.0) -> dict:
    kinds = collections.Counter(r["kind"] for r in results)
    per_check = {}
    for c in CHECKS:
        applicable = [r for r in results if r["kind"] in ("ptr", "annual")] if c != "parsed" else results
        failed = [r for r in applicable if c in r["failures"]]
        per_check[c] = {
            "files": len(applicable),
            "failed": len(failed),
            "pass_rate": round(1 - len(failed) / len(applicable), 4) if applicable else None,
        }
    clean = sum(1 for r in results if not r["failures"])
    flags = collections.Counter(re.sub(r":.*", "", w) for r in results for w in r.get("flagged", []))
    return {
        "files": len(results),
        "kinds": dict(kinds),
        "rows": sum(r["rows"] for r in results),
        "clean_files": clean,
        "flagged": dict(flags.most_common()),
        "flagged_files": sum(1 for r in results if r.get("flagged")),
        "seconds": round(seconds, 1),
        "checks": per_check,
        "failing": [r for r in results if r["failures"]],
    }


def markdown(report: dict, limit: int = 200) -> str:
    out = [
        f"Files: {report['files']} ({', '.join(f'{k}: {v}' for k, v in sorted(report['kinds'].items()))}); "
        f"rows parsed: {report['rows']}; files passing every check: {report['clean_files']}",
        "",
        "| check | files | failed | pass rate |",
        "|---|---:|---:|---:|",
    ]
    for c, s in report["checks"].items():
        rate = "n/a" if s["pass_rate"] is None else f"{s['pass_rate'] * 100:.1f}%"
        out.append(f"| {c} | {s['files']} | {s['failed']} | {rate} |")
    if report.get("flagged"):
        out += [
            "",
            f"Flagged filer anomalies (kept as filed, warning on the row; {report['flagged_files']} files):",
            "",
        ]
        out += [f"- {k}: {v} rows" for k, v in report["flagged"].items()]
    if report["failing"]:
        out += ["", "Failing files:", ""]
        for r in report["failing"][:limit]:
            reasons = "; ".join(
                f"{k}: {v[0]}" + (f" (+{len(v) - 1})" if len(v) > 1 else "") for k, v in r["failures"].items()
            )
            out.append(f"- `{Path(r['file']).name}` ({r['kind']}): {reasons}")
        if len(report["failing"]) > limit:
            out.append(f"- ... {len(report['failing']) - limit} more")
    return "\n".join(out)
