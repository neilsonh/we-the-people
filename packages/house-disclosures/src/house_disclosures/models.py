from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class Trade:
    owner: Optional[str]
    asset: str
    asset_type: Optional[str]
    ticker: Optional[str]
    transaction_type: Optional[str]
    trade_date: Optional[str]
    notification_date: Optional[str]
    amount_min: Optional[int]
    amount_max: Optional[int]
    amount_text: str
    page: int
    filing_status: Optional[str] = None
    description: Optional[str] = None
    comments: Optional[str] = None
    subholding_of: Optional[str] = None
    location: Optional[str] = None
    cap_gains_over_200: Optional[bool] = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class Holding:
    owner: Optional[str]
    asset: str
    asset_type: Optional[str]
    ticker: Optional[str]
    value_min: Optional[int]
    value_max: Optional[int]
    value_text: str
    income_types: list[str]
    income_min: Optional[int]
    income_max: Optional[int]
    income_text: str
    page: int
    description: Optional[str] = None
    comments: Optional[str] = None
    location: Optional[str] = None
    subholding_of: Optional[str] = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class Row:
    schedule: str
    page: int
    cells: dict[str, str]
    warnings: list[str] = field(default_factory=list)


@dataclass
class Filing:
    kind: str
    filing_id: Optional[str] = None
    filer_name: Optional[str] = None
    filer_status: Optional[str] = None
    state_district: Optional[str] = None
    filing_date: Optional[str] = None
    filing_type: Optional[str] = None
    filing_year: Optional[int] = None
    pages: int = 0
    trades: list[Trade] = field(default_factory=list)
    holdings: list[Holding] = field(default_factory=list)
    schedules: dict[str, list[Row]] = field(default_factory=dict)
    expected_rows: Optional[int] = None
    ocr: Optional[dict] = None
    needs_review: bool = False
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)
