import io
import zipfile
from datetime import datetime

FILES = {
    "cn": (
        "campaign_candidates",
        [
            "cand_id",
            "name",
            "party",
            "election_year",
            "state",
            "office",
            "district",
            "incumbent_challenger",
            "status",
            "principal_committee_id",
            None,
            None,
            None,
            None,
            None,
        ],
        ["cand_id"],
    ),
    "cm": (
        "campaign_committees",
        [
            "cmte_id",
            "name",
            None,
            None,
            None,
            None,
            None,
            None,
            "designation",
            "committee_type",
            "party",
            "filing_frequency",
            "org_type",
            "connected_org",
            "cand_id",
        ],
        ["cmte_id"],
    ),
    "ccl": (
        "campaign_candidate_committees",
        ["cand_id", "election_year", None, "cmte_id", "committee_type", "designation", "linkage_id"],
        ["linkage_id"],
    ),
    "weball": (
        "campaign_totals",
        [
            "cand_id",
            "name",
            "incumbent_challenger",
            None,
            "party",
            "receipts",
            "from_authorized",
            "disbursements",
            "to_authorized",
            "cash_start",
            "cash_end",
            "candidate_contributions",
            "candidate_loans",
            "other_loans",
            "candidate_loan_repayments",
            "other_loan_repayments",
            "debts",
            "individual_contributions",
            "state",
            "district",
            "special_election",
            "primary_election",
            "runoff_election",
            "general_election",
            "general_election_pct",
            "pac_contributions",
            "party_contributions",
            "coverage_end",
            "individual_refunds",
            "committee_refunds",
        ],
        ["cand_id"],
    ),
    "webk": (
        "campaign_pac_totals",
        [
            "cmte_id",
            "name",
            "committee_type",
            "designation",
            "filing_frequency",
            "receipts",
            "from_affiliates",
            "individual_contributions",
            "other_committee_contributions",
            "candidate_contributions",
            "candidate_loans",
            "loans_received",
            "disbursements",
            "to_affiliates",
            "individual_refunds",
            "committee_refunds",
            "candidate_loan_repayments",
            "loan_repayments",
            "cash_start",
            "cash_end",
            "debts",
            "nonfederal_transfers",
            "given_to_committees",
            "independent_expenditures",
            "party_coordinated",
            "nonfederal_share",
            "coverage_end",
        ],
        ["cmte_id"],
    ),
    "pas2": (
        "campaign_contributions",
        [
            "cmte_id",
            "amendment",
            "report_type",
            "election",
            "image_num",
            "transaction_type",
            "entity_type",
            "name",
            "city",
            "state",
            None,
            None,
            None,
            "given_date",
            "amount",
            "recipient_cmte_id",
            "cand_id",
            None,
            None,
            "memo_code",
            "memo_text",
            "sub_id",
        ],
        ["sub_id"],
    ),
}
NUMBERS = {"election_year", "amount", "general_election_pct"}
DATES = {"given_date", "coverage_end"}


def lines(zip_bytes):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        with z.open(z.namelist()[0]) as f:
            yield from io.TextIOWrapper(f, encoding="latin-1", newline="")


def value(column, raw, money_columns):
    raw = raw.strip()
    if raw == "":
        return None
    if column in DATES:
        for pattern in ("%m%d%Y", "%m/%d/%Y"):
            try:
                return datetime.strptime(raw, pattern).date().isoformat()
            except ValueError:
                continue
        return None
    if column in NUMBERS or column in money_columns:
        try:
            number = float(raw)
        except ValueError:
            return None
        return int(number) if column == "election_year" else number
    return raw


def rows(name, zip_bytes, cycle, money_columns):
    _, layout, _ = FILES[name]
    keep = [(i, c) for i, c in enumerate(layout) if c]
    for n, line in enumerate(lines(zip_bytes), 1):
        fields = line.rstrip("\r\n").split("|")
        if len(fields) != len(layout):
            raise ValueError(f"FEC {name}{str(cycle)[2:]} line {n}: {len(fields)} columns, expected {len(layout)}")
        yield [cycle] + [value(c, fields[i], money_columns) for i, c in keep]


def columns(name):
    return ["cycle"] + [c for c in FILES[name][1] if c]
