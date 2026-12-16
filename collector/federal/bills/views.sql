DROP VIEW IF EXISTS member_bill_stats CASCADE;
CREATE VIEW member_bill_stats AS
SELECT b.sponsor_id AS bioguide_id,
       COUNT(*) AS sponsored,
       SUM((b.became_law_date IS NOT NULL)::int) AS became_law,
       SUM((b.passed_house_date IS NOT NULL OR b.passed_senate_date IS NOT NULL)::int) AS passed_a_chamber,
       SUM((EXISTS (SELECT 1 FROM bill_cosponsors c WHERE c.bill_id = b.id AND c.withdrawn_date IS NULL))::int) AS with_cosponsors,
       SUM((EXISTS (SELECT 1 FROM bill_cosponsors c JOIN members m ON m.bioguide_id = c.bioguide_id WHERE c.bill_id = b.id AND c.withdrawn_date IS NULL AND m.party != s.party))::int) AS bipartisan,
       round1(100.0 * SUM((EXISTS (SELECT 1 FROM bill_cosponsors c JOIN members m ON m.bioguide_id = c.bioguide_id WHERE c.bill_id = b.id AND c.withdrawn_date IS NULL AND m.party != s.party))::int) / NULLIF(SUM((EXISTS (SELECT 1 FROM bill_cosponsors c WHERE c.bill_id = b.id AND c.withdrawn_date IS NULL))::int), 0)) AS bipartisan_pct
FROM bills b JOIN members s ON s.bioguide_id = b.sponsor_id
WHERE b.bill_type IN ('hr', 's', 'hjres', 'sjres')
GROUP BY b.sponsor_id;
DROP VIEW IF EXISTS daily_activity CASCADE;
CREATE VIEW daily_activity AS
SELECT r.vote_date AS day, r.chamber, 'roll_call' AS kind, r.id AS ref, r.bill_id, r.category AS what,
       r.question, COALESCE(b.short_title, b.title, r.description) AS title, r.result
FROM roll_calls r LEFT JOIN bills b ON b.id = r.bill_id
WHERE r.category IN ('passage', 'nomination', 'veto_override')
UNION ALL
SELECT a.action_date, a.chamber, 'bill_action', a.bill_id, a.bill_id,
       CASE a.action_code WHEN '8000' THEN 'passed_house' WHEN '17000' THEN 'passed_senate'
            WHEN '36000' THEN 'became_law' WHEN '31000' THEN 'vetoed' END,
       NULL, COALESCE(b.short_title, b.title), a.text
FROM bill_actions a JOIN bills b ON b.id = a.bill_id
WHERE a.action_code IN ('8000', '17000', '36000', '31000');
