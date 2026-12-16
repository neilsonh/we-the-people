CREATE TABLE IF NOT EXISTS census_variables (
    year BIGINT NOT NULL, variable TEXT NOT NULL, label TEXT, concept TEXT,
    PRIMARY KEY (year, variable)
);
CREATE TABLE IF NOT EXISTS census_profiles (
    year BIGINT NOT NULL, geo_type TEXT NOT NULL CHECK (geo_type IN ('state', 'district')),
    state TEXT NOT NULL, district BIGINT NOT NULL, name TEXT, facts JSONB NOT NULL,
    PRIMARY KEY (year, geo_type, state, district)
);
CREATE EXTENSION IF NOT EXISTS postgis SCHEMA public;
CREATE TABLE IF NOT EXISTS district_shapes (
    congress BIGINT NOT NULL, state TEXT NOT NULL, district BIGINT NOT NULL,
    name TEXT, vintage TEXT, loaded_at TEXT NOT NULL,
    geom geometry(MultiPolygon, 4326) NOT NULL,
    PRIMARY KEY (congress, state, district)
);
CREATE INDEX IF NOT EXISTS district_shapes_geom ON district_shapes USING GIST (geom);
