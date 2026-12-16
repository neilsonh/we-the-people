CREATE TABLE IF NOT EXISTS people (
    person_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS person_ids (
    scheme TEXT NOT NULL, value TEXT NOT NULL,
    person_id TEXT NOT NULL REFERENCES people(person_id),
    added_at TEXT NOT NULL,
    PRIMARY KEY (scheme, value)
);
CREATE INDEX IF NOT EXISTS person_ids_person ON person_ids(person_id);
CREATE TABLE IF NOT EXISTS person_merges (
    old_id TEXT PRIMARY KEY,
    new_id TEXT NOT NULL REFERENCES people(person_id),
    merged_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS person_id_conflicts (
    record_scheme TEXT NOT NULL, record_id TEXT NOT NULL,
    scheme TEXT NOT NULL, value TEXT NOT NULL,
    held_by TEXT NOT NULL, reason TEXT NOT NULL,
    PRIMARY KEY (record_scheme, record_id, scheme, value)
);
