DROP VIEW IF EXISTS member_profile CASCADE;
CREATE VIEW member_profile AS
SELECT m.bioguide_id, m.full_name, m.party, m.state, m.district, m.chamber, m.in_office, m.photo_url,
       t.website, t.contact_form, t.phone, t.office, t.senate_class, t.state_rank, t.how AS took_seat_by,
       t.start_date AS term_start, t.end_date AS term_end,
       CAST(substr(t.end_date, 1, 4) AS INTEGER) - (substr(t.end_date, 6, 2) = '01')::int AS seat_election_year,
       (SELECT MIN(start_date) FROM terms a WHERE a.bioguide_id = m.bioguide_id) AS first_took_office,
       (SELECT MIN(start_date) FROM terms a WHERE a.bioguide_id = m.bioguide_id AND a.chamber = t.chamber)
           AS in_chamber_since,
       (SELECT COUNT(*) FROM terms a WHERE a.bioguide_id = m.bioguide_id AND a.chamber = t.chamber) AS terms_in_chamber
FROM members m
JOIN terms t ON t.bioguide_id = m.bioguide_id
 AND t.start_date = (SELECT MAX(start_date) FROM terms x WHERE x.bioguide_id = m.bioguide_id);
DROP VIEW IF EXISTS member_scorecard CASCADE;
CREATE VIEW member_scorecard AS
SELECT m.bioguide_id, m.full_name, m.party, m.state, m.district, m.chamber, m.photo_url,
       vs.roll_calls, vs.missed_pct, vs.with_party_pct,
       COALESCE(bs.sponsored, 0) AS sponsored, COALESCE(bs.became_law, 0) AS became_law,
       bs.bipartisan_pct
FROM members m
LEFT JOIN member_vote_stats vs ON vs.bioguide_id = m.bioguide_id
LEFT JOIN member_bill_stats bs ON bs.bioguide_id = m.bioguide_id
WHERE m.in_office = 1;
