from __future__ import annotations

import re
from datetime import date
from typing import Optional

VALUE_BRACKETS = [
    (1, 1_000),
    (1_001, 15_000),
    (15_001, 50_000),
    (50_001, 100_000),
    (100_001, 250_000),
    (250_001, 500_000),
    (500_001, 1_000_000),
    (1_000_001, 5_000_000),
    (5_000_001, 25_000_000),
    (25_000_001, 50_000_000),
    (50_000_001, None),
]
SPOUSE_OVER_1M = (1_000_001, None)
INCOME_BRACKETS = [
    (1, 200),
    (201, 1_000),
    (1_001, 2_500),
    (2_501, 5_000),
    (5_001, 15_000),
    (15_001, 50_000),
    (50_001, 100_000),
    (100_001, 1_000_000),
    (1_000_001, 5_000_000),
    (5_000_001, None),
]

OWNERS = {"": "self", "SP": "spouse", "JT": "joint", "DC": "dependent"}

TRANSACTION_TYPES = {"P": "purchase", "S": "sale", "S (partial)": "sale_partial", "E": "exchange"}

ASSET_TYPES = {
    "4K": "401K and Other Non-Federal Retirement Accounts",
    "5C": "529 College Savings Plan",
    "5F": "529 Portfolio",
    "5P": "529 Prepaid Tuition Plan",
    "AB": "Asset-Backed Securities",
    "BA": "Bank Accounts, Money Market Accounts and CDs",
    "BK": "Brokerage Accounts",
    "CO": "Collectibles",
    "CS": "Corporate Securities (Bonds and Notes)",
    "CT": "Cryptocurrency",
    "DB": "Defined Benefit Pension",
    "DO": "Debts Owed to the Filer",
    "DS": "Delaware Statutory Trust",
    "EF": "Exchange Traded Funds (ETF)",
    "EQ": "Excepted/Qualified Blind Trust",
    "ET": "Exchange Traded Notes",
    "FA": "Farms",
    "FE": "Foreign Exchange (Currency)",
    "FN": "Fixed Annuity",
    "FU": "Futures",
    "GS": "Government Securities and Agency Debt",
    "HE": "Hedge Funds & Private Equity Funds (EIF)",
    "HN": "Hedge Funds & Private Equity Funds (non-EIF)",
    "IC": "Investment Club",
    "IH": "IRA (Held in Cash)",
    "IP": "Intellectual Property & Royalties",
    "IR": "IRA",
    "MA": "Managed Accounts (e.g., SMA and UMA)",
    "MF": "Mutual Funds",
    "MO": "Mineral/Oil/Gas Rights",
    "OI": "Ownership Interest (Holding Investments)",
    "OL": "Ownership Interest (Engaged in a Trade or Business)",
    "OP": "Options",
    "OT": "Other",
    "PE": "Pensions",
    "PM": "Precious Metals",
    "PS": "Stock (Not Publicly Traded)",
    "RE": "Real Estate Invest. Trust (REIT)",
    "RP": "Real Property",
    "RS": "Restricted Stock Units (RSUs)",
    "SA": "Stock Appreciation Right",
    "ST": "Stocks (including ADRs)",
    "TR": "Trust",
    "VA": "Variable Annuity",
    "VI": "Variable Insurance",
    "WU": "Whole/Universal Insurance",
}

_MONEY = r"\$\s*([\d,]+)"
_RANGE = re.compile(_MONEY + r"\s*-\s*" + _MONEY)
_OVER = re.compile(r"over\s*" + _MONEY, re.I)
_EXACT = re.compile(r"^\s*\$\s*([\d,]*)(?:\.\d{1,2})?\s*$")
_NONE = re.compile(r"^\s*none\b", re.I)
_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_TICKER = re.compile(r"(?<![0-9])\(([A-Z][A-Z0-9]{0,5}(?:[.\-/$][A-Z0-9]{1,3})?)\)")


_SQUARE_TICKER = re.compile(r"\[([A-Z][A-Z0-9]{0,5}(?:[.\-/$][A-Z0-9]{1,3})?)\]")


def _int(s: str) -> int:
    return int(s.replace(",", ""))


def parse_bracket(text: str, brackets=VALUE_BRACKETS, allow_exact=False):
    t = " ".join(text.split())
    if not t:
        return None, None, "missing"
    if _NONE.match(t):
        return 0, 0, None
    if t.lower() in ("not applicable", "n/a"):
        return None, None, None
    if re.search(r"spouse/dc\s*over\s*\$\s*1,000,000", t, re.I):
        return SPOUSE_OVER_1M[0], None, None
    m = _RANGE.search(t)
    if m:
        lo, hi = _int(m.group(1)), _int(m.group(2))
        return lo, hi, None if (lo, hi) in brackets else "not_official_bracket"
    m = _OVER.search(t)
    if m:
        lo = _int(m.group(1)) + 1
        return lo, None, None if (lo, None) in brackets else "not_official_bracket"
    m = _EXACT.match(t)
    if m and re.search(r"\d", t):
        v = _int(m.group(1) or "0")
        return v, v, None if allow_exact else "exact figure, not a bracket"
    return None, None, "unparsed"


def parse_date(text: str) -> tuple[Optional[str], Optional[str]]:
    m = _DATE.match(text.strip())
    if not m:
        return None, "unparsed"
    mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        return date(y, mo, d).isoformat(), None
    except ValueError:
        return None, "invalid"


NOT_TICKERS = {"NYSE", "NASDAQ", "AMEX", "ARCA", "OTC", "ETF", "LLC", "LP", "USD", "USA", "ADR", "REIT"}


def find_ticker(asset: str) -> Optional[str]:
    found = [t for t in _TICKER.findall(asset) if t not in NOT_TICKERS]
    if not found:
        found = [t for t in _SQUARE_TICKER.findall(asset) if t not in NOT_TICKERS and t not in ASSET_TYPES]
    return found[-1] if found else None


def owner_name(code: str) -> Optional[str]:
    return OWNERS.get(code.strip().upper())
