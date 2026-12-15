CREATE TABLE IF NOT EXISTS members (
    bioguide_id TEXT PRIMARY KEY,
    lis_id TEXT UNIQUE,
    first_name TEXT NOT NULL, last_name TEXT NOT NULL, full_name TEXT NOT NULL,
    birthday TEXT, gender TEXT,
    party TEXT, state TEXT, district BIGINT,
    chamber TEXT CHECK (chamber IN ('house', 'senate')),
    in_office BIGINT NOT NULL DEFAULT 0,
    photo_url TEXT
);
ALTER TABLE members ADD COLUMN IF NOT EXISTS nickname TEXT;
ALTER TABLE members ADD COLUMN IF NOT EXISTS official_photo_url TEXT;
CREATE TABLE IF NOT EXISTS member_fec_ids (
    bioguide_id TEXT NOT NULL REFERENCES members(bioguide_id),
    fec_id TEXT NOT NULL,
    PRIMARY KEY (bioguide_id, fec_id)
);
CREATE INDEX IF NOT EXISTS member_fec_ids_fec ON member_fec_ids(fec_id);
CREATE TABLE IF NOT EXISTS terms (
    bioguide_id TEXT NOT NULL REFERENCES members(bioguide_id),
    chamber TEXT NOT NULL CHECK (chamber IN ('house', 'senate')),
    start_date TEXT NOT NULL, end_date TEXT NOT NULL,
    state TEXT NOT NULL, district BIGINT, party TEXT,
    PRIMARY KEY (bioguide_id, start_date)
);
CREATE TABLE IF NOT EXISTS member_links (
    bioguide_id TEXT NOT NULL REFERENCES members(bioguide_id),
    kind TEXT NOT NULL, value TEXT NOT NULL,
    PRIMARY KEY (bioguide_id, kind, value)
);
CREATE TABLE IF NOT EXISTS committees (
    id TEXT PRIMARY KEY,
    parent_id TEXT REFERENCES committees(id),
    name TEXT NOT NULL,
    chamber TEXT,
    url TEXT
);
CREATE TABLE IF NOT EXISTS committee_members (
    committee_id TEXT NOT NULL REFERENCES committees(id),
    bioguide_id TEXT NOT NULL REFERENCES members(bioguide_id),
    side TEXT, rank BIGINT, title TEXT,
    PRIMARY KEY (committee_id, bioguide_id)
);
ALTER TABLE terms ADD COLUMN IF NOT EXISTS how TEXT;
ALTER TABLE terms ADD COLUMN IF NOT EXISTS end_type TEXT;
ALTER TABLE terms ADD COLUMN IF NOT EXISTS senate_class BIGINT;
ALTER TABLE terms ADD COLUMN IF NOT EXISTS state_rank TEXT;
ALTER TABLE terms ADD COLUMN IF NOT EXISTS website TEXT;
ALTER TABLE terms ADD COLUMN IF NOT EXISTS contact_form TEXT;
ALTER TABLE terms ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE terms ADD COLUMN IF NOT EXISTS office TEXT;
CREATE TABLE IF NOT EXISTS seat_history (
    bioguide_id TEXT NOT NULL,
    name TEXT NOT NULL,
    chamber TEXT NOT NULL CHECK (chamber IN ('house', 'senate')),
    state TEXT NOT NULL, district BIGINT, senate_class BIGINT,
    party TEXT,
    start_date TEXT NOT NULL, end_date TEXT NOT NULL,
    how TEXT, end_type TEXT,
    PRIMARY KEY (bioguide_id, chamber, start_date)
);
CREATE INDEX IF NOT EXISTS seat_history_seat ON seat_history(chamber, state, district, senate_class, start_date);
