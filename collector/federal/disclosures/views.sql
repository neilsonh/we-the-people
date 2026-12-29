DROP VIEW IF EXISTS current_trades CASCADE;
CREATE VIEW current_trades AS
SELECT * FROM stock_trades WHERE replaced_by IS NULL AND COALESCE(change, '') <> 'Deleted';
DROP VIEW IF EXISTS trade_scores CASCADE;
CREATE VIEW trade_scores AS
SELECT t.filing_id, t.seq, t.bioguide_id, t.ticker, t.trade_date, t.transaction_type,
       t.amount_min, COALESCE(t.amount_max, t.amount_min) AS amount_max,
       (t.amount_min + COALESCE(t.amount_max, t.amount_min)) / 2.0 AS amount_mid,
       CASE WHEN t.transaction_type = 'purchase' THEN 1 ELSE -1 END * (r.r30 - r.s30) AS score_30,
       CASE WHEN t.transaction_type = 'purchase' THEN 1 ELSE -1 END * (r.r91 - r.s91) AS score_91,
       CASE WHEN t.transaction_type = 'purchase' THEN 1 ELSE -1 END * (r.r182 - r.s182) AS score_182
FROM current_trades t JOIN trade_returns r ON r.filing_id = t.filing_id AND r.seq = t.seq
WHERE t.transaction_type IN ('purchase', 'sale', 'sale_partial')
      AND COALESCE(t.asset_type, 'ST') IN ('ST', 'EF', 'ET', 'OT');
DROP VIEW IF EXISTS member_trade_performance CASCADE;
CREATE VIEW member_trade_performance AS
SELECT bioguide_id,
       COUNT(score_91) AS scored,
       SUM((transaction_type = 'purchase' AND score_91 IS NOT NULL)::int) AS buys_scored,
       SUM((transaction_type <> 'purchase' AND score_91 IS NOT NULL)::int) AS sales_scored,
       round1(AVG(score_91)) AS avg_score_3m,
       round1(SUM(score_91 * amount_mid) / SUM(CASE WHEN score_91 IS NOT NULL THEN amount_mid END)) AS dollar_score_3m,
       round1(100.0 * SUM((score_91 > 0)::int) / COUNT(score_91)) AS hit_rate_3m,
       round1(AVG(CASE WHEN transaction_type = 'purchase' THEN score_91 END)) AS buys_avg_3m,
       round1(AVG(CASE WHEN transaction_type <> 'purchase' THEN score_91 END)) AS sales_avg_3m,
       COUNT(score_182) AS scored_6m, round1(AVG(score_182)) AS avg_score_6m
FROM trade_scores WHERE bioguide_id IS NOT NULL GROUP BY bioguide_id;
DROP VIEW IF EXISTS member_net_worth CASCADE;
DROP VIEW IF EXISTS annual_net_worth CASCADE;
CREATE VIEW annual_net_worth AS
WITH a AS (
    SELECT filing_id, COUNT(*) AS assets, SUM(value_min) AS lo, SUM(COALESCE(value_max, value_min)) AS hi,
           SUM((value_min IS NOT NULL AND value_max IS NULL)::int) AS open_ended, SUM((value_min IS NULL)::int) AS no_value
    FROM annual_assets WHERE owner IS DISTINCT FROM 'dependent' GROUP BY filing_id
), d AS (
    SELECT filing_id, COUNT(*) AS debts, SUM(amount_min) AS lo, SUM(COALESCE(amount_max, amount_min)) AS hi,
           SUM((amount_max IS NULL)::int) AS open_ended
    FROM annual_debts WHERE owner IS DISTINCT FROM 'dependent' GROUP BY filing_id
)
SELECT f.filing_id, f.bioguide_id, f.report_year, f.filing_date, f.source_url,
       COALESCE(a.assets, 0) AS assets, COALESCE(d.debts, 0) AS debts,
       COALESCE(a.lo, 0) AS assets_low, COALESCE(a.hi, 0) AS assets_high,
       COALESCE(d.lo, 0) AS debts_low, COALESCE(d.hi, 0) AS debts_high,
       COALESCE(a.lo, 0) - COALESCE(d.hi, 0) AS net_low,
       trunc((COALESCE(a.lo, 0) + COALESCE(a.hi, 0) - COALESCE(d.lo, 0) - COALESCE(d.hi, 0)) / 2)::bigint AS net_mid,
       COALESCE(a.hi, 0) - COALESCE(d.lo, 0) AS net_high,
       COALESCE(a.open_ended, 0) AS open_ended, COALESCE(a.no_value, 0) AS no_value,
       COALESCE(d.open_ended, 0) AS debts_open_ended
FROM annual_filings f LEFT JOIN a USING (filing_id) LEFT JOIN d USING (filing_id)
WHERE f.status = 'parsed';
CREATE VIEW member_net_worth AS
SELECT * FROM (
    SELECT n.*, ROW_NUMBER() OVER (
        PARTITION BY bioguide_id, report_year ORDER BY filing_date DESC, filing_id DESC) AS newest
    FROM annual_net_worth n WHERE bioguide_id IS NOT NULL
) ranked WHERE newest = 1;
DROP VIEW IF EXISTS member_trade_stats CASCADE;
DROP VIEW IF EXISTS trade_reports CASCADE;
CREATE VIEW trade_reports AS
WITH RECURSIVE earlier AS (
    SELECT t.replaced_by AS filing_id, COALESCE(t.ticker, t.asset) AS what, f.filing_date
    FROM stock_trades t JOIN ptr_filings f USING (filing_id) WHERE t.replaced_by IS NOT NULL
    UNION
    SELECT t.replaced_by, e.what, e.filing_date
    FROM earlier e JOIN stock_trades t ON t.filing_id = e.filing_id AND COALESCE(t.ticker, t.asset) = e.what
    WHERE t.replaced_by IS NOT NULL
), first AS (
    SELECT filing_id, what, MIN(filing_date) AS filed FROM earlier GROUP BY filing_id, what
), filed AS (
    SELECT t.filing_id, t.seq, t.bioguide_id, t.trade_date, LEAST(f.filing_date, first.filed) AS filed_date
    FROM current_trades t JOIN ptr_filings f USING (filing_id)
    LEFT JOIN first ON first.filing_id = t.filing_id AND first.what = COALESCE(t.ticker, t.asset)
)
SELECT *, day_or_null(filed_date) - day_or_null(trade_date) AS days_to_report FROM filed;
CREATE VIEW member_trade_stats AS
SELECT t.bioguide_id, COUNT(*) AS trades,
       SUM((t.transaction_type = 'purchase')::int) AS purchases,
       SUM((t.transaction_type IN ('sale', 'sale_partial'))::int) AS sales,
       SUM(t.amount_min) AS total_min, SUM(t.amount_max) AS total_max,
       MAX(t.trade_date) AS last_trade,
       round1(AVG(r.days_to_report)) AS avg_days_to_report,
       SUM((r.days_to_report > 45)::int) AS reported_late
FROM current_trades t JOIN trade_reports r USING (filing_id, seq)
WHERE t.bioguide_id IS NOT NULL GROUP BY t.bioguide_id;
