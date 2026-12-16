CREATE TABLE IF NOT EXISTS lobbying_filings (
    filing_uuid TEXT PRIMARY KEY,
    filing_year BIGINT NOT NULL, filing_period TEXT, filing_type TEXT, filing_type_name TEXT,
    registrant_id BIGINT, registrant_name TEXT, registrant_description TEXT,
    client_id BIGINT, client_name TEXT, client_description TEXT, client_state TEXT,
    income DOUBLE PRECISION, expenses DOUBLE PRECISION,
    termination_date TEXT, posted_at TEXT NOT NULL, document_url TEXT
);
CREATE INDEX IF NOT EXISTS lobbying_filings_client ON lobbying_filings(client_id);
CREATE INDEX IF NOT EXISTS lobbying_filings_registrant ON lobbying_filings(registrant_id);
CREATE TABLE IF NOT EXISTS lobbying_activities (
    filing_uuid TEXT NOT NULL REFERENCES lobbying_filings(filing_uuid),
    seq BIGINT NOT NULL, issue_code TEXT, issue TEXT, description TEXT,
    PRIMARY KEY (filing_uuid, seq)
);
CREATE TABLE IF NOT EXISTS lobbying_activity_lobbyists (
    filing_uuid TEXT NOT NULL REFERENCES lobbying_filings(filing_uuid),
    seq BIGINT NOT NULL, lobbyist_id BIGINT NOT NULL, name TEXT, covered_position TEXT, is_new BIGINT,
    PRIMARY KEY (filing_uuid, seq, lobbyist_id)
);
CREATE TABLE IF NOT EXISTS lobbying_activity_targets (
    filing_uuid TEXT NOT NULL REFERENCES lobbying_filings(filing_uuid),
    seq BIGINT NOT NULL, entity_id BIGINT NOT NULL, name TEXT,
    PRIMARY KEY (filing_uuid, seq, entity_id)
);
CREATE TABLE IF NOT EXISTS lobbying_bills (
    filing_uuid TEXT NOT NULL REFERENCES lobbying_filings(filing_uuid),
    seq BIGINT NOT NULL, bill_id TEXT NOT NULL, written_as TEXT,
    PRIMARY KEY (filing_uuid, seq, bill_id)
);
CREATE INDEX IF NOT EXISTS lobbying_bills_bill ON lobbying_bills(bill_id);
CREATE TABLE IF NOT EXISTS lobbying_contribution_reports (
    filing_uuid TEXT PRIMARY KEY,
    filing_year BIGINT NOT NULL, filing_period TEXT, filer_type TEXT,
    registrant_id BIGINT, registrant_name TEXT, lobbyist_id BIGINT, lobbyist_name TEXT,
    no_contributions BIGINT, posted_at TEXT NOT NULL, document_url TEXT
);
CREATE TABLE IF NOT EXISTS lobbying_contributions (
    filing_uuid TEXT NOT NULL REFERENCES lobbying_contribution_reports(filing_uuid),
    seq BIGINT NOT NULL, contribution_type TEXT, contributor TEXT, payee TEXT, honoree TEXT,
    amount DOUBLE PRECISION, given_date TEXT,
    bioguide_id TEXT, matched_by TEXT,
    PRIMARY KEY (filing_uuid, seq)
);
CREATE INDEX IF NOT EXISTS lobbying_contributions_member ON lobbying_contributions(bioguide_id);
