CREATE TABLE IF NOT EXISTS roll_calls (
    id TEXT PRIMARY KEY,
    chamber TEXT NOT NULL CHECK (chamber IN ('house', 'senate')),
    congress BIGINT NOT NULL, session BIGINT NOT NULL, number BIGINT NOT NULL,
    vote_date TEXT NOT NULL, vote_time TEXT,
    question TEXT, description TEXT,
    category TEXT NOT NULL CHECK (category IN ('passage', 'amendment', 'nomination', 'cloture', 'procedural', 'veto_override', 'quorum', 'election', 'other')),
    result TEXT, requires TEXT,
    bill_id TEXT, nomination TEXT, amendment TEXT,
    yea BIGINT, nay BIGINT, present BIGINT, not_voting BIGINT,
    source_url TEXT NOT NULL,
    UNIQUE (chamber, congress, session, number)
);
CREATE INDEX IF NOT EXISTS roll_calls_date ON roll_calls(vote_date);
CREATE INDEX IF NOT EXISTS roll_calls_bill ON roll_calls(bill_id);
CREATE TABLE IF NOT EXISTS votes (
    roll_call_id TEXT NOT NULL REFERENCES roll_calls(id),
    bioguide_id TEXT NOT NULL,
    position TEXT NOT NULL CHECK (position IN ('yea', 'nay', 'present', 'not_voting', 'other')),
    choice TEXT,
    party TEXT,
    PRIMARY KEY (roll_call_id, bioguide_id)
);
CREATE INDEX IF NOT EXISTS votes_member ON votes(bioguide_id);
