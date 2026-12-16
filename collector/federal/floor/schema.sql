CREATE TABLE IF NOT EXISTS floor_schedule (
    chamber TEXT NOT NULL CHECK (chamber IN ('house', 'senate')),
    item_id TEXT NOT NULL,
    week TEXT NOT NULL,
    category TEXT, legis_num TEXT, bill_id TEXT, title TEXT,
    added TEXT, removed TEXT, doc_url TEXT,
    PRIMARY KEY (chamber, item_id)
);
CREATE TABLE IF NOT EXISTS senate_sessions (
    day TEXT PRIMARY KEY,
    legislative_day TEXT,
    convene TEXT, adjourn TEXT, adjourn_type TEXT, next_convene TEXT, next_pro_forma BIGINT
);
CREATE TABLE IF NOT EXISTS nominations (
    citation TEXT PRIMARY KEY,
    congress BIGINT, number BIGINT, part BIGINT,
    organization TEXT, military BIGINT, received_date TEXT,
    description TEXT, committee TEXT, calendar_number TEXT, on_calendar BIGINT NOT NULL DEFAULT 0,
    latest_action_date TEXT, latest_action TEXT, updated TEXT
);
CREATE TABLE IF NOT EXISTS nomination_actions (
    citation TEXT NOT NULL REFERENCES nominations(citation),
    action_date TEXT NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY (citation, action_date, text)
);
