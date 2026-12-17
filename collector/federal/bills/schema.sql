CREATE TABLE IF NOT EXISTS bills (
    id TEXT PRIMARY KEY,
    congress BIGINT NOT NULL, bill_type TEXT NOT NULL, number BIGINT NOT NULL,
    title TEXT, short_title TEXT,
    sponsor_id TEXT,
    introduced_date TEXT, policy_area TEXT,
    latest_action_date TEXT, latest_action TEXT,
    passed_house_date TEXT, passed_senate_date TEXT, to_president_date TEXT,
    vetoed_date TEXT, became_law_date TEXT, law_number TEXT,
    url TEXT,
    source_modified TEXT, updated_at TEXT NOT NULL,
    UNIQUE (congress, bill_type, number)
);
CREATE INDEX IF NOT EXISTS bills_sponsor ON bills(sponsor_id);
CREATE TABLE IF NOT EXISTS bill_summaries (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    version_code TEXT NOT NULL,
    action_date TEXT, action_desc TEXT,
    text TEXT NOT NULL,
    PRIMARY KEY (bill_id, version_code)
);
CREATE TABLE IF NOT EXISTS bill_cosponsors (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    bioguide_id TEXT NOT NULL,
    is_original BIGINT NOT NULL,
    sponsored_date TEXT, withdrawn_date TEXT,
    PRIMARY KEY (bill_id, bioguide_id)
);
CREATE TABLE IF NOT EXISTS bill_actions (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    seq BIGINT NOT NULL,
    action_date TEXT NOT NULL,
    action_code TEXT, action_type TEXT, chamber TEXT,
    text TEXT NOT NULL,
    PRIMARY KEY (bill_id, seq)
);
CREATE INDEX IF NOT EXISTS bill_actions_date ON bill_actions(action_date);
CREATE TABLE IF NOT EXISTS bill_cost_estimates (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    url TEXT NOT NULL, pub_date TEXT, title TEXT, description TEXT,
    PRIMARY KEY (bill_id, url)
);
CREATE TABLE IF NOT EXISTS bill_reports (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    citation TEXT NOT NULL,
    PRIMARY KEY (bill_id, citation)
);
CREATE INDEX IF NOT EXISTS bill_reports_citation ON bill_reports(citation);
CREATE TABLE IF NOT EXISTS bill_text_versions (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    version TEXT NOT NULL, version_name TEXT, version_date TEXT, url TEXT NOT NULL,
    read_at TEXT,
    PRIMARY KEY (bill_id, version)
);
CREATE TABLE IF NOT EXISTS bill_amendments (
    id TEXT PRIMARY KEY,
    congress BIGINT NOT NULL, amendment_type TEXT NOT NULL, number BIGINT NOT NULL, chamber TEXT,
    bill_id TEXT, amends_amendment_id TEXT,
    purpose TEXT, description TEXT,
    sponsor_id TEXT, sponsor_name TEXT, on_behalf_of_id TEXT,
    submitted_date TEXT, proposed_date TEXT, latest_action_date TEXT, latest_action TEXT, updated TEXT
);
CREATE INDEX IF NOT EXISTS bill_amendments_bill ON bill_amendments(bill_id);
CREATE INDEX IF NOT EXISTS bill_amendments_sponsor ON bill_amendments(sponsor_id);
CREATE TABLE IF NOT EXISTS bill_amendment_cosponsors (
    amendment_id TEXT NOT NULL REFERENCES bill_amendments(id),
    bioguide_id TEXT NOT NULL,
    is_original BIGINT, sponsored_date TEXT, withdrawn_date TEXT,
    PRIMARY KEY (amendment_id, bioguide_id)
);
CREATE TABLE IF NOT EXISTS bill_amendment_actions (
    amendment_id TEXT NOT NULL REFERENCES bill_amendments(id),
    seq BIGINT NOT NULL,
    action_date TEXT NOT NULL, action_code TEXT, action_type TEXT, chamber TEXT, text TEXT,
    roll_call_id TEXT,
    PRIMARY KEY (amendment_id, seq)
);
CREATE TABLE IF NOT EXISTS bill_files (
    path TEXT PRIMARY KEY,
    bill_id TEXT NOT NULL,
    listed_modified TEXT NOT NULL,
    fetched_modified TEXT
);
ALTER TABLE bills ADD COLUMN IF NOT EXISTS authority_statement TEXT;
ALTER TABLE bills ADD COLUMN IF NOT EXISTS official_title TEXT;
CREATE TABLE IF NOT EXISTS bill_related (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    related_id TEXT NOT NULL,
    relationship TEXT NOT NULL,
    PRIMARY KEY (bill_id, related_id, relationship)
);
