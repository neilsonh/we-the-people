CREATE OR REPLACE VIEW person_offices AS
SELECT i.person_id, 'federal' AS level, m.chamber AS office, m.state, m.district::text AS district, m.party,
       m.in_office, 'bioguide' AS record_scheme, m.bioguide_id AS record_id
FROM members m JOIN person_ids i ON i.scheme = 'bioguide' AND i.value = m.bioguide_id
UNION ALL
SELECT i.person_id, 'state', COALESCE(s.title, s.chamber), s.state, s.district, s.party,
       s.in_office, 'openstates', s.id
FROM state_people s JOIN person_ids i ON i.scheme = 'openstates' AND i.value = s.id;
