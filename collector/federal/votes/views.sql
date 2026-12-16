DROP VIEW IF EXISTS party_majority CASCADE;
CREATE VIEW party_majority AS
SELECT roll_call_id, party,
       CASE WHEN SUM((position = 'yea')::int) > SUM((position = 'nay')::int) THEN 'yea'
            WHEN SUM((position = 'nay')::int) > SUM((position = 'yea')::int) THEN 'nay' END AS majority
FROM votes WHERE party IS NOT NULL GROUP BY roll_call_id, party;
DROP VIEW IF EXISTS member_vote_stats CASCADE;
CREATE VIEW member_vote_stats AS
SELECT v.bioguide_id,
       COUNT(*) AS roll_calls,
       SUM((v.position = 'not_voting')::int) AS missed,
       round1(100.0 * SUM((v.position = 'not_voting')::int) / COUNT(*)) AS missed_pct,
       SUM((v.position IN ('yea', 'nay') AND pm.majority IS NOT NULL)::int) AS party_line_chances,
       round1(100.0 * SUM((v.position = pm.majority)::int)
             / NULLIF(SUM((v.position IN ('yea', 'nay') AND pm.majority IS NOT NULL)::int), 0)) AS with_party_pct
FROM votes v
JOIN roll_calls r ON r.id = v.roll_call_id
LEFT JOIN party_majority pm ON pm.roll_call_id = v.roll_call_id AND pm.party = v.party
WHERE r.category NOT IN ('quorum', 'election')
GROUP BY v.bioguide_id;
