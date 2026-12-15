CREATE TABLE IF NOT EXISTS committee_meetings (
    event_id TEXT PRIMARY KEY,
    congress BIGINT NOT NULL, chamber TEXT,
    listed_updated TEXT NOT NULL, fetched_updated TEXT,
    meeting_type TEXT, status TEXT, meeting_date TEXT, title TEXT,
    building TEXT, room TEXT, transcript_url TEXT
);
CREATE INDEX IF NOT EXISTS committee_meetings_date ON committee_meetings(meeting_date);
CREATE TABLE IF NOT EXISTS committee_meeting_committees (
    event_id TEXT NOT NULL REFERENCES committee_meetings(event_id),
    system_code TEXT NOT NULL, committee_id TEXT, name TEXT,
    PRIMARY KEY (event_id, system_code)
);
CREATE TABLE IF NOT EXISTS committee_meeting_witnesses (
    event_id TEXT NOT NULL REFERENCES committee_meetings(event_id),
    seq BIGINT NOT NULL, name TEXT, position TEXT, organization TEXT,
    PRIMARY KEY (event_id, seq)
);
CREATE TABLE IF NOT EXISTS committee_meeting_documents (
    event_id TEXT NOT NULL REFERENCES committee_meetings(event_id),
    seq BIGINT NOT NULL, source TEXT NOT NULL, document_type TEXT, name TEXT, description TEXT, format TEXT, url TEXT,
    PRIMARY KEY (event_id, seq)
);
CREATE TABLE IF NOT EXISTS committee_meeting_items (
    event_id TEXT NOT NULL REFERENCES committee_meetings(event_id),
    kind TEXT NOT NULL, ref TEXT NOT NULL,
    PRIMARY KEY (event_id, kind, ref)
);
CREATE INDEX IF NOT EXISTS committee_meeting_items_ref ON committee_meeting_items(ref);
