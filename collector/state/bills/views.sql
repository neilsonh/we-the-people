CREATE MATERIALIZED VIEW IF NOT EXISTS state_scorecard AS
SELECT s.person_id,
       COUNT(*) FILTER (WHERE s.is_primary = 1) AS led,
       COUNT(*) FILTER (WHERE s.is_primary = 0) AS joined,
       COUNT(*) FILTER (
           WHERE s.is_primary = 1 AND COALESCE(b.became_law_date, b.signed_date) IS NOT NULL
             AND (b.vetoed_date IS NULL OR b.vetoed_date <= COALESCE(b.became_law_date, b.signed_date))
       ) AS laws
FROM state_bill_sponsors s
JOIN state_bills b ON b.id = s.bill_id
WHERE s.person_id IS NOT NULL
  AND split_part(COALESCE(b.kind, ''), ',', 1) !~ 'resolution|memorial|proclamation|commemoration'
GROUP BY s.person_id;
CREATE UNIQUE INDEX IF NOT EXISTS state_scorecard_person ON state_scorecard(person_id);
