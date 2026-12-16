CREATE TABLE IF NOT EXISTS campaign_candidates (
    cycle BIGINT NOT NULL, cand_id TEXT NOT NULL,
    name TEXT, party TEXT, election_year BIGINT, office TEXT, state TEXT, district TEXT,
    incumbent_challenger TEXT, status TEXT, principal_committee_id TEXT,
    PRIMARY KEY (cycle, cand_id)
);
CREATE TABLE IF NOT EXISTS campaign_committees (
    cycle BIGINT NOT NULL, cmte_id TEXT NOT NULL,
    name TEXT, designation TEXT, committee_type TEXT, party TEXT, filing_frequency TEXT,
    org_type TEXT, connected_org TEXT, cand_id TEXT,
    PRIMARY KEY (cycle, cmte_id)
);
CREATE TABLE IF NOT EXISTS campaign_candidate_committees (
    cycle BIGINT NOT NULL, linkage_id TEXT NOT NULL,
    cand_id TEXT NOT NULL, cmte_id TEXT NOT NULL, election_year BIGINT, committee_type TEXT, designation TEXT,
    PRIMARY KEY (cycle, linkage_id)
);
CREATE INDEX IF NOT EXISTS campaign_candidate_committees_cand ON campaign_candidate_committees(cand_id);
CREATE TABLE IF NOT EXISTS campaign_totals (
    cycle BIGINT NOT NULL, cand_id TEXT NOT NULL,
    name TEXT, incumbent_challenger TEXT, party TEXT,
    receipts DOUBLE PRECISION, from_authorized DOUBLE PRECISION, disbursements DOUBLE PRECISION,
    to_authorized DOUBLE PRECISION, cash_start DOUBLE PRECISION, cash_end DOUBLE PRECISION,
    candidate_contributions DOUBLE PRECISION, candidate_loans DOUBLE PRECISION, other_loans DOUBLE PRECISION,
    candidate_loan_repayments DOUBLE PRECISION, other_loan_repayments DOUBLE PRECISION, debts DOUBLE PRECISION,
    individual_contributions DOUBLE PRECISION, state TEXT, district TEXT,
    special_election TEXT, primary_election TEXT, runoff_election TEXT, general_election TEXT,
    general_election_pct DOUBLE PRECISION, pac_contributions DOUBLE PRECISION, party_contributions DOUBLE PRECISION,
    coverage_end TEXT, individual_refunds DOUBLE PRECISION, committee_refunds DOUBLE PRECISION,
    PRIMARY KEY (cycle, cand_id)
);
CREATE TABLE IF NOT EXISTS campaign_pac_totals (
    cycle BIGINT NOT NULL, cmte_id TEXT NOT NULL,
    name TEXT, committee_type TEXT, designation TEXT, filing_frequency TEXT,
    receipts DOUBLE PRECISION, from_affiliates DOUBLE PRECISION, individual_contributions DOUBLE PRECISION,
    other_committee_contributions DOUBLE PRECISION, candidate_contributions DOUBLE PRECISION,
    candidate_loans DOUBLE PRECISION, loans_received DOUBLE PRECISION, disbursements DOUBLE PRECISION,
    to_affiliates DOUBLE PRECISION, individual_refunds DOUBLE PRECISION, committee_refunds DOUBLE PRECISION,
    candidate_loan_repayments DOUBLE PRECISION, loan_repayments DOUBLE PRECISION,
    cash_start DOUBLE PRECISION, cash_end DOUBLE PRECISION, debts DOUBLE PRECISION,
    nonfederal_transfers DOUBLE PRECISION, given_to_committees DOUBLE PRECISION,
    independent_expenditures DOUBLE PRECISION, party_coordinated DOUBLE PRECISION, nonfederal_share DOUBLE PRECISION,
    coverage_end TEXT,
    PRIMARY KEY (cycle, cmte_id)
);
CREATE TABLE IF NOT EXISTS campaign_contributions (
    sub_id TEXT PRIMARY KEY,
    cycle BIGINT NOT NULL, cmte_id TEXT NOT NULL, cand_id TEXT, recipient_cmte_id TEXT,
    amendment TEXT, report_type TEXT, election TEXT, transaction_type TEXT, entity_type TEXT,
    name TEXT, city TEXT, state TEXT, given_date TEXT, amount DOUBLE PRECISION,
    image_num TEXT, memo_code TEXT, memo_text TEXT
);
CREATE INDEX IF NOT EXISTS campaign_contributions_cand ON campaign_contributions(cand_id);
CREATE INDEX IF NOT EXISTS campaign_contributions_cmte ON campaign_contributions(cmte_id);
CREATE TABLE IF NOT EXISTS campaign_loads (
    cycle BIGINT NOT NULL, file TEXT NOT NULL, loaded_at TEXT NOT NULL, row_count BIGINT NOT NULL,
    PRIMARY KEY (cycle, file)
);
