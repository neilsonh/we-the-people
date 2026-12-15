CREATE TABLE IF NOT EXISTS ptr_filings (
    filing_id TEXT PRIMARY KEY, year BIGINT NOT NULL,
    chamber TEXT NOT NULL DEFAULT 'house' CHECK (chamber IN ('house', 'senate')),
    first_name TEXT, last_name TEXT, state_district TEXT, bioguide_id TEXT,
    filing_date TEXT, status TEXT NOT NULL DEFAULT 'listed', trades BIGINT, source_url TEXT NOT NULL,
    error TEXT, read_by TEXT, title TEXT, parser BIGINT
);
CREATE TABLE IF NOT EXISTS stock_trades (
    filing_id TEXT NOT NULL REFERENCES ptr_filings(filing_id),
    seq BIGINT NOT NULL,
    bioguide_id TEXT,
    owner TEXT, asset TEXT NOT NULL, asset_type TEXT, ticker TEXT,
    transaction_type TEXT NOT NULL, trade_date TEXT, notified_date TEXT,
    amount_min BIGINT, amount_max BIGINT, change TEXT, replaced_by TEXT,
    PRIMARY KEY (filing_id, seq)
);
CREATE INDEX IF NOT EXISTS stock_trades_member ON stock_trades(bioguide_id, trade_date);
CREATE INDEX IF NOT EXISTS stock_trades_ticker ON stock_trades(ticker);
CREATE TABLE IF NOT EXISTS stock_prices (
    ticker TEXT NOT NULL, day TEXT NOT NULL, close DOUBLE PRECISION NOT NULL, PRIMARY KEY (ticker, day)
);
CREATE TABLE IF NOT EXISTS price_tickers (
    ticker TEXT PRIMARY KEY, status TEXT NOT NULL, first_day TEXT, last_day TEXT, checked_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trade_returns (
    filing_id TEXT NOT NULL, seq BIGINT NOT NULL, ticker TEXT NOT NULL, base_day TEXT NOT NULL, base_price DOUBLE PRECISION,
    r30 DOUBLE PRECISION, s30 DOUBLE PRECISION, r91 DOUBLE PRECISION, s91 DOUBLE PRECISION, r182 DOUBLE PRECISION, s182 DOUBLE PRECISION,
    PRIMARY KEY (filing_id, seq)
);
CREATE TABLE IF NOT EXISTS annual_filings (
    filing_id TEXT PRIMARY KEY, report_year BIGINT NOT NULL, report_type TEXT NOT NULL,
    first_name TEXT, last_name TEXT, state_district TEXT, bioguide_id TEXT,
    filing_date TEXT, status TEXT NOT NULL, source_url TEXT NOT NULL, error TEXT
);
CREATE INDEX IF NOT EXISTS annual_filings_member ON annual_filings(bioguide_id, report_year);
CREATE TABLE IF NOT EXISTS annual_assets (
    filing_id TEXT NOT NULL REFERENCES annual_filings(filing_id), seq BIGINT NOT NULL,
    owner TEXT, asset TEXT, asset_type TEXT, ticker TEXT, account TEXT,
    value_min BIGINT, value_max BIGINT, value_text TEXT, income_min BIGINT, income_max BIGINT,
    PRIMARY KEY (filing_id, seq)
);
CREATE TABLE IF NOT EXISTS annual_debts (
    filing_id TEXT NOT NULL REFERENCES annual_filings(filing_id), seq BIGINT NOT NULL,
    owner TEXT, creditor TEXT, debt_type TEXT, incurred TEXT,
    amount_min BIGINT, amount_max BIGINT, amount_text TEXT,
    PRIMARY KEY (filing_id, seq)
);
CREATE TABLE IF NOT EXISTS senate_ptr_listing (
    id BIGINT PRIMARY KEY CHECK (id = 1), listed_through TEXT NOT NULL
);
ALTER TABLE ptr_filings ADD COLUMN IF NOT EXISTS chamber TEXT NOT NULL DEFAULT 'house' CHECK (chamber IN ('house', 'senate'));
ALTER TABLE ptr_filings ADD COLUMN IF NOT EXISTS error TEXT;
ALTER TABLE annual_filings ADD COLUMN IF NOT EXISTS read_by TEXT;
ALTER TABLE ptr_filings ADD COLUMN IF NOT EXISTS read_by TEXT;
ALTER TABLE ptr_filings ADD COLUMN IF NOT EXISTS title TEXT;
ALTER TABLE ptr_filings ADD COLUMN IF NOT EXISTS parser BIGINT;
ALTER TABLE stock_trades ADD COLUMN IF NOT EXISTS change TEXT;
ALTER TABLE stock_trades ADD COLUMN IF NOT EXISTS replaced_by TEXT;
CREATE INDEX IF NOT EXISTS ptr_filings_chamber ON ptr_filings(chamber, status);
