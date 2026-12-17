CREATE TABLE IF NOT EXISTS state_people (
    id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    chamber TEXT,
    district TEXT,
    name TEXT NOT NULL, given_name TEXT, family_name TEXT,
    party TEXT, gender TEXT, birth_date TEXT,
    email TEXT, photo_url TEXT,
    capitol_address TEXT, capitol_phone TEXT, district_address TEXT, district_phone TEXT,
    in_office BIGINT NOT NULL DEFAULT 0,
    seen_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS state_people_seat ON state_people(state, chamber, district);
CREATE TABLE IF NOT EXISTS state_person_links (
    id TEXT NOT NULL REFERENCES state_people(id),
    kind TEXT NOT NULL, value TEXT NOT NULL,
    PRIMARY KEY (id, kind, value)
);
ALTER TABLE state_people ADD COLUMN IF NOT EXISTS title TEXT;
ALTER TABLE state_people ADD COLUMN IF NOT EXISTS term_start TEXT;
ALTER TABLE state_people ADD COLUMN IF NOT EXISTS term_end TEXT;
CREATE TABLE IF NOT EXISTS state_rosters (
    state TEXT PRIMARY KEY,
    changed_on TEXT
);
ALTER TABLE state_rosters ADD COLUMN IF NOT EXISTS committees_changed_on TEXT;
ALTER TABLE state_rosters ALTER COLUMN changed_on DROP NOT NULL;
CREATE TABLE IF NOT EXISTS state_committees (
    id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    chamber TEXT NOT NULL,
    name TEXT NOT NULL,
    url TEXT,
    active BIGINT NOT NULL DEFAULT 0,
    seen_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS state_committees_state ON state_committees(state, chamber);
CREATE TABLE IF NOT EXISTS state_committee_members (
    committee_id TEXT NOT NULL REFERENCES state_committees(id),
    position BIGINT NOT NULL,
    person_id TEXT,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    PRIMARY KEY (committee_id, position)
);
CREATE INDEX IF NOT EXISTS state_committee_members_person ON state_committee_members(person_id);
