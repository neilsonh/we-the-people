import io
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime

from core.fetch import fetch
from core.settings import DATA
from federal.disclosures import endpoints as ep
from federal.disclosures import trades
from house_disclosures import parse
from house_disclosures.values import parse_bracket

SOURCE = "disclosures-clerk.house.gov"
HOUSE_PDFS = ep.HOUSE_DISCLOSURES + "%"
REPORTS = {"O": "annual", "H": "new_filer", "A": "amendment"}
RANGE = re.compile(r"\$[\d,]+\s*-\s*\$[\d,]+|Over \$[\d,]+")
NO_VALUE = re.compile(r"^(undetermined|not applicable|n/a)?$", re.I)


def parse_index(zip_bytes, year):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".xml"))
        root = ET.fromstring(zf.read(name).decode("utf-8-sig"))
    rows = [{c.tag: (c.text or "").strip() for c in m} for m in root.iter("Member")]
    members = {(r["Last"], r["StateDst"]) for r in rows if r["FilingType"] in ("O", "H")}
    return [
        {
            "filing_id": r["DocID"],
            "report_year": year,
            "report_type": REPORTS[r["FilingType"]],
            "first_name": r["First"],
            "last_name": r["Last"],
            "state_district": r["StateDst"],
            "filing_date": datetime.strptime(r["FilingDate"], "%m/%d/%Y").date().isoformat()
            if r["FilingDate"]
            else None,
            "electronic": len(r["DocID"]) == 8 and r["DocID"].startswith("1"),
            "source_url": ep.HOUSE_ANNUAL_PDF.format(year=year, doc_id=r["DocID"]),
        }
        for r in rows
        if r["FilingType"] in REPORTS and (r["Last"], r["StateDst"]) in members
    ]


def save_filing(conn, f):
    conn.execute(
        """INSERT INTO annual_filings (filing_id, report_year, report_type, first_name, last_name, state_district,
                                       bioguide_id, filing_date, status, source_url)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(filing_id) DO UPDATE SET
               bioguide_id = COALESCE(excluded.bioguide_id, annual_filings.bioguide_id)""",
        (
            f["filing_id"],
            f["report_year"],
            f["report_type"],
            f["first_name"],
            f["last_name"],
            f["state_district"],
            trades.match_member(conn, f),
            f["filing_date"],
            "listed" if f["electronic"] else "paper",
            f["source_url"],
        ),
    )


def read_report(filing, report_year):
    problems = []
    if filing.kind != "annual":
        return [], [], [f"not an annual report: {filing.kind}"]
    if filing.filing_year != report_year:
        problems.append(f"report covers {filing.filing_year}, index says {report_year}")
    if filing.expected_rows != len(filing.holdings):
        problems.append(f"read {len(filing.holdings)} assets, the form shows {filing.expected_rows}")
    problems += [w for w in filing.warnings if "unreadable" in w or "Schedule A" in w or "column header" in w]
    assets, debts = [], []
    for h in filing.holdings:
        if h.value_min is None and not NO_VALUE.match(h.value_text.strip()):
            problems.append(f"asset value {h.value_text!r}")
        assets.append(
            (h.owner, h.asset, h.asset_type, h.ticker, h.subholding_of, h.value_min, h.value_max, h.value_text)
            + (h.income_min, h.income_max)
        )
    for r in filing.schedules.get("liabilities", []):
        text = next((v for k, v in r.cells.items() if k.startswith("Amount")), "")
        if not text:
            ranges = RANGE.findall(" ".join(v for k, v in r.cells.items() if k not in ("comments", "description")))
            text = ranges[0] if len(ranges) == 1 else ""
        low, high, _ = parse_bracket(text)
        if low is None:
            problems.append(f"debt amount {text!r}")
        owner = {"": "self", "SP": "spouse", "JT": "joint", "DC": "dependent"}.get(r.cells.get("Owner", ""))
        debts.append(
            (owner, r.cells.get("Creditor"), r.cells.get("Type"), r.cells.get("Date Incurred"), low, high, text)
        )
    return assets, debts, problems


def save_report(conn, filing_id, assets, debts, problems):
    conn.execute("DELETE FROM annual_assets WHERE filing_id = ?", (filing_id,))
    conn.execute("DELETE FROM annual_debts WHERE filing_id = ?", (filing_id,))
    conn.executemany(
        "INSERT INTO annual_assets VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [(filing_id, i, *a) for i, a in enumerate(assets, 1)],
    )
    conn.executemany(
        "INSERT INTO annual_debts VALUES (?,?,?,?,?,?,?,?,?)", [(filing_id, i, *d) for i, d in enumerate(debts, 1)]
    )
    conn.execute(
        "UPDATE annual_filings SET status = ?, error = ? WHERE filing_id = ?",
        ("review" if problems else "parsed", "; ".join(problems)[:500] or None, filing_id),
    )


def sync(conn, years, deadline, budget):
    listed = 0
    for year in years:
        index = fetch(conn, SOURCE, ep.HOUSE_DISCLOSURE_INDEX.format(year=year), raw=True, missing_ok=True)
        for f in parse_index(index, year) if index else []:
            save_filing(conn, f)
            listed += 1
        conn.commit()
    todo = conn.execute(
        "SELECT filing_id, report_year, source_url FROM annual_filings WHERE status = 'listed' AND source_url ILIKE ?"
        " ORDER BY report_year DESC, filing_date DESC LIMIT ?",
        (HOUSE_PDFS, budget),
    ).fetchall()
    counts = {"parsed": 0, "review": 0, "missing": 0}
    for row in todo:
        if time.time() >= deadline:
            break
        path = DATA / "raw" / "annual" / str(row["report_year"]) / f"{row['filing_id']}.pdf"
        if path.exists():
            pdf = path.read_bytes()
        else:
            pdf = fetch(conn, SOURCE, row["source_url"], raw=True, missing_ok=True)
        if pdf is None:
            conn.execute("UPDATE annual_filings SET status = 'missing' WHERE filing_id = ?", (row["filing_id"],))
            counts["missing"] += 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(pdf)
            assets, debts, problems = read_report(parse(pdf), row["report_year"])
            save_report(conn, row["filing_id"], assets, debts, problems)
            counts["review" if problems else "parsed"] += 1
        conn.commit()
    left = conn.execute(
        "SELECT COUNT(*) FROM annual_filings WHERE status = 'listed' AND source_url ILIKE ?", (HOUSE_PDFS,)
    ).fetchone()[0]
    return {"reports_listed": listed, **counts, "left": left}
