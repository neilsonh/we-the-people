CREATE EXTENSION IF NOT EXISTS postgis SCHEMA public;
CREATE TABLE IF NOT EXISTS state_district_shapes (
    state TEXT NOT NULL, chamber TEXT NOT NULL, code TEXT NOT NULL,
    name TEXT NOT NULL, short_name TEXT NOT NULL,
    vintage TEXT, loaded_at TEXT NOT NULL,
    geom geometry(MultiPolygon, 4326) NOT NULL,
    PRIMARY KEY (state, chamber, code)
);
CREATE INDEX IF NOT EXISTS state_district_shapes_geom ON state_district_shapes USING GIST (geom);
CREATE TABLE IF NOT EXISTS state_district_people (
    person_id TEXT PRIMARY KEY,
    state TEXT NOT NULL, chamber TEXT NOT NULL, code TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS state_district_people_seat ON state_district_people(state, chamber, code);
