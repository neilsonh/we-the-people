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
    matched_by TEXT,
    url TEXT,
    text TEXT,
    PRIMARY KEY (bill_id, granule_id)
);
CREATE TABLE IF NOT EXISTS bill_statement_speakers (
    bill_id TEXT NOT NULL,
    granule_id TEXT NOT NULL,
    bioguide_id TEXT NOT NULL,
    PRIMARY KEY (bill_id, granule_id, bioguide_id),
    FOREIGN KEY (bill_id, granule_id) REFERENCES bill_statements(bill_id, granule_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS bill_statement_speakers_member ON bill_statement_speakers(bioguide_id);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'bill_statements' AND column_name = 'speakers') THEN
        INSERT INTO bill_statement_speakers (bill_id, granule_id, bioguide_id)
        SELECT bill_id, granule_id, unnest(string_to_array(speakers, ',')) FROM bill_statements WHERE speakers IS NOT NULL
        ON CONFLICT DO NOTHING;
        ALTER TABLE bill_statements DROP COLUMN speakers;
    END IF;
END $$;
