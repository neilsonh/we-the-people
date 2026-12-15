CREATE TABLE IF NOT EXISTS census_variables (
    year BIGINT NOT NULL, variable TEXT NOT NULL, label TEXT, concept TEXT,
    PRIMARY KEY (year, variable)
);
CREATE TABLE IF NOT EXISTS census_profiles (
    year BIGINT NOT NULL, geo_type TEXT NOT NULL CHECK (geo_type IN ('state', 'district')),
    state TEXT NOT NULL, district BIGINT NOT NULL, name TEXT, facts JSONB NOT NULL,
    PRIMARY KEY (year, geo_type, state, district)
);
