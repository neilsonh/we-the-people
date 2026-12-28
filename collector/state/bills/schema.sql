CREATE TABLE IF NOT EXISTS state_sessions (
    state TEXT NOT NULL,
    identifier TEXT NOT NULL,
    name TEXT, classification TEXT,
    start_date TEXT, end_date TEXT,
    file_url TEXT, file_updated_at TEXT,
    loaded_updated_at TEXT,
    PRIMARY KEY (state, identifier)
);
CREATE TABLE IF NOT EXISTS state_bills (
    id TEXT PRIMARY KEY,
    state TEXT NOT NULL, session TEXT NOT NULL,
    identifier TEXT NOT NULL,
    title TEXT NOT NULL,
    chamber TEXT, kind TEXT, subjects TEXT,
    abstract TEXT, abstract_note TEXT,
    first_action_date TEXT, latest_action_date TEXT, latest_action TEXT,
    passed_lower_date TEXT, passed_upper_date TEXT, passed_legislature_date TEXT,
    signed_date TEXT, vetoed_date TEXT, became_law_date TEXT,
    url TEXT
);
CREATE INDEX IF NOT EXISTS state_bills_session ON state_bills(state, session, latest_action_date);
CREATE TABLE IF NOT EXISTS state_bill_sponsors (
    bill_id TEXT NOT NULL,
    seq BIGINT NOT NULL,
    name TEXT NOT NULL,
    person_id TEXT,
    is_primary BIGINT NOT NULL,
    classification TEXT,
    PRIMARY KEY (bill_id, seq)
);
CREATE INDEX IF NOT EXISTS state_bill_sponsors_person ON state_bill_sponsors(person_id);
CREATE TABLE IF NOT EXISTS state_bill_actions (
    bill_id TEXT NOT NULL,
    seq BIGINT NOT NULL,
    action_date TEXT,
    chamber TEXT,
    text TEXT NOT NULL,
    classification TEXT,
    PRIMARY KEY (bill_id, seq)
);
CREATE TABLE IF NOT EXISTS state_bill_versions (
    bill_id TEXT NOT NULL,
    seq BIGINT NOT NULL,
    kind TEXT NOT NULL,
    note TEXT, version_date TEXT,
    url TEXT NOT NULL, media_type TEXT,
    PRIMARY KEY (bill_id, kind, seq)
);
CREATE TABLE IF NOT EXISTS state_votes (
    vote_no BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id TEXT NOT NULL,
    state TEXT NOT NULL, session TEXT NOT NULL,
    bill_id TEXT,
    chamber TEXT,
    vote_date TEXT,
    motion TEXT,
    result TEXT,
    yes BIGINT, no BIGINT, other BIGINT,
    url TEXT,
    UNIQUE (state, session, id)
);
CREATE INDEX IF NOT EXISTS state_votes_bill ON state_votes(bill_id);
CREATE INDEX IF NOT EXISTS state_votes_session ON state_votes(state, session);
CREATE TABLE IF NOT EXISTS state_vote_people (
    vote_no BIGINT NOT NULL,
    seq BIGINT NOT NULL,
    person_id TEXT,
    name TEXT NOT NULL,
    option TEXT NOT NULL,
    PRIMARY KEY (vote_no, seq)
);
CREATE INDEX IF NOT EXISTS state_vote_people_person ON state_vote_people(person_id) WHERE person_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS state_bill_descriptions (
    bill_id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    general TEXT, highlights TEXT,
    version TEXT, url TEXT, problem TEXT,
    seen TEXT NOT NULL,
    checked_at TEXT NOT NULL
);
