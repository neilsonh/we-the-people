CREATE TABLE IF NOT EXISTS bill_purposes (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    version TEXT NOT NULL,
    seq BIGINT NOT NULL,
    heading TEXT NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (bill_id, version, seq)
);
CREATE TABLE IF NOT EXISTS committee_reports (
    citation TEXT PRIMARY KEY,
    package TEXT,
    url TEXT,
    text TEXT,
    status TEXT,
    fetched_at TEXT
);
CREATE TABLE IF NOT EXISTS record_remarks (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    day TEXT NOT NULL,
    page TEXT NOT NULL,
    checked_at TEXT,
    PRIMARY KEY (bill_id, day, page)
);
CREATE TABLE IF NOT EXISTS bill_statements (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    granule_id TEXT NOT NULL,
    day TEXT NOT NULL,
    title TEXT,
    speakers TEXT,
    matched_by TEXT,
    url TEXT,
    text TEXT,
    PRIMARY KEY (bill_id, granule_id)
);
