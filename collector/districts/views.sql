DROP VIEW IF EXISTS member_census CASCADE;
CREATE VIEW member_census AS
SELECT m.bioguide_id, p.year, p.geo_type, p.state, p.district, p.name, p.facts
FROM members m
JOIN census_profiles p ON p.state = m.state AND (
    (m.chamber = 'house' AND p.geo_type = 'district' AND p.district = COALESCE(m.district, 0))
    OR (m.chamber = 'senate' AND p.geo_type = 'state')
)
WHERE m.in_office = 1 AND p.year = (SELECT MAX(year) FROM census_profiles);
