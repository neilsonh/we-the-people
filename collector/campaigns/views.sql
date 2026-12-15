DROP VIEW IF EXISTS member_campaign_money CASCADE;
CREATE VIEW member_campaign_money AS
SELECT f.bioguide_id, t.cycle, t.cand_id, t.receipts, t.disbursements, t.cash_end, t.debts,
       t.individual_contributions, t.pac_contributions, t.party_contributions,
       t.candidate_contributions + t.candidate_loans AS own_money, t.coverage_end
FROM member_fec_ids f JOIN campaign_totals t ON t.cand_id = f.fec_id;
