import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.environ.get("WE_THE_PEOPLE_DATA") or Path.home() / ".we-the-people")
DB_PATH = DATA / "congress.db"

POSITIONS = ("yea", "nay", "present", "not_voting", "other")
CATEGORIES = (
    "passage",
    "amendment",
    "nomination",
    "cloture",
    "procedural",
    "veto_override",
    "quorum",
    "election",
    "other",
)

TABLES = f"""
CREATE TABLE IF NOT EXISTS members (
    bioguide_id TEXT PRIMARY KEY,
    lis_id TEXT UNIQUE,
    first_name TEXT NOT NULL, last_name TEXT NOT NULL, full_name TEXT NOT NULL,
    birthday TEXT, gender TEXT,
    party TEXT, state TEXT, district INTEGER,
    chamber TEXT CHECK (chamber IN ('house', 'senate')),
    in_office INTEGER NOT NULL DEFAULT 0,
    photo_url TEXT
);
CREATE TABLE IF NOT EXISTS terms (
    bioguide_id TEXT NOT NULL REFERENCES members(bioguide_id),
    chamber TEXT NOT NULL CHECK (chamber IN ('house', 'senate')),
    start_date TEXT NOT NULL, end_date TEXT NOT NULL,
    state TEXT NOT NULL, district INTEGER, party TEXT,
    PRIMARY KEY (bioguide_id, start_date)
);
CREATE TABLE IF NOT EXISTS member_links (
    bioguide_id TEXT NOT NULL REFERENCES members(bioguide_id),
    kind TEXT NOT NULL, value TEXT NOT NULL,
    PRIMARY KEY (bioguide_id, kind, value)
);
CREATE TABLE IF NOT EXISTS floor_schedule (
    chamber TEXT NOT NULL CHECK (chamber IN ('house', 'senate')),
    item_id TEXT NOT NULL,
    week TEXT NOT NULL,
    category TEXT, legis_num TEXT, bill_id TEXT, title TEXT,
    added TEXT, removed TEXT, doc_url TEXT,
    PRIMARY KEY (chamber, item_id)
);
CREATE TABLE IF NOT EXISTS senate_sessions (
    day TEXT PRIMARY KEY,
    legislative_day TEXT,
    convene TEXT, adjourn TEXT, adjourn_type TEXT, next_convene TEXT, next_pro_forma INTEGER
);
CREATE TABLE IF NOT EXISTS nominations (
    citation TEXT PRIMARY KEY,
    congress INTEGER, number INTEGER, part INTEGER,
    organization TEXT, military INTEGER, received_date TEXT,
    description TEXT, committee TEXT, calendar_number TEXT, on_calendar INTEGER NOT NULL DEFAULT 0,
    latest_action_date TEXT, latest_action TEXT, updated TEXT
);
CREATE TABLE IF NOT EXISTS nomination_actions (
    citation TEXT NOT NULL REFERENCES nominations(citation),
    action_date TEXT NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY (citation, action_date, text)
);
CREATE TABLE IF NOT EXISTS committees (
    id TEXT PRIMARY KEY,
    parent_id TEXT REFERENCES committees(id),
    name TEXT NOT NULL,
    chamber TEXT,
    url TEXT
);
CREATE TABLE IF NOT EXISTS committee_members (
    committee_id TEXT NOT NULL REFERENCES committees(id),
    bioguide_id TEXT NOT NULL REFERENCES members(bioguide_id),
    side TEXT, rank INTEGER, title TEXT,
    PRIMARY KEY (committee_id, bioguide_id)
);
CREATE TABLE IF NOT EXISTS bills (
    id TEXT PRIMARY KEY,
    congress INTEGER NOT NULL, bill_type TEXT NOT NULL, number INTEGER NOT NULL,
    title TEXT, short_title TEXT,
    sponsor_id TEXT,
    introduced_date TEXT, policy_area TEXT,
    latest_action_date TEXT, latest_action TEXT,
    passed_house_date TEXT, passed_senate_date TEXT, to_president_date TEXT,
    vetoed_date TEXT, became_law_date TEXT, law_number TEXT,
    url TEXT,
    source_modified TEXT, updated_at TEXT NOT NULL,
    UNIQUE (congress, bill_type, number)
);
CREATE INDEX IF NOT EXISTS bills_sponsor ON bills(sponsor_id);
CREATE TABLE IF NOT EXISTS bill_summaries (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    version_code TEXT NOT NULL,
    action_date TEXT, action_desc TEXT,
    text TEXT NOT NULL,
    PRIMARY KEY (bill_id, version_code)
);
CREATE TABLE IF NOT EXISTS bill_cosponsors (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    bioguide_id TEXT NOT NULL,
    is_original INTEGER NOT NULL,
    sponsored_date TEXT, withdrawn_date TEXT,
    PRIMARY KEY (bill_id, bioguide_id)
);
CREATE TABLE IF NOT EXISTS bill_actions (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    seq INTEGER NOT NULL,
    action_date TEXT NOT NULL,
    action_code TEXT, action_type TEXT, chamber TEXT,
    text TEXT NOT NULL,
    PRIMARY KEY (bill_id, seq)
);
CREATE INDEX IF NOT EXISTS bill_actions_date ON bill_actions(action_date);
CREATE TABLE IF NOT EXISTS bill_cost_estimates (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    url TEXT NOT NULL, pub_date TEXT, title TEXT, description TEXT,
    PRIMARY KEY (bill_id, url)
);
CREATE TABLE IF NOT EXISTS bill_reports (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    citation TEXT NOT NULL,
    PRIMARY KEY (bill_id, citation)
);
CREATE INDEX IF NOT EXISTS bill_reports_citation ON bill_reports(citation);
CREATE TABLE IF NOT EXISTS bill_text_versions (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    version TEXT NOT NULL, version_name TEXT, version_date TEXT, url TEXT NOT NULL,
    read_at TEXT,
    PRIMARY KEY (bill_id, version)
);
CREATE TABLE IF NOT EXISTS bill_purposes (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    version TEXT NOT NULL,
    seq INTEGER NOT NULL,
    heading TEXT NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (bill_id, version, seq)
);
CREATE TABLE IF NOT EXISTS committee_reports (
    citation TEXT PRIMARY KEY,
    package TEXT,
    url TEXT,
    text TEXT,
    status TEXT,
    fetched_at TEXT
);
CREATE TABLE IF NOT EXISTS record_remarks (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    day TEXT NOT NULL,
    page TEXT NOT NULL,
    checked_at TEXT,
    PRIMARY KEY (bill_id, day, page)
);
CREATE TABLE IF NOT EXISTS bill_statements (
    bill_id TEXT NOT NULL REFERENCES bills(id),
    granule_id TEXT NOT NULL,
    day TEXT NOT NULL,
    title TEXT,
    speakers TEXT,
    matched_by TEXT,
    url TEXT,
    text TEXT,
    PRIMARY KEY (bill_id, granule_id)
);
CREATE TABLE IF NOT EXISTS bill_files (
    path TEXT PRIMARY KEY,
    bill_id TEXT NOT NULL,
    listed_modified TEXT NOT NULL,
    fetched_modified TEXT
);
CREATE TABLE IF NOT EXISTS roll_calls (
    id TEXT PRIMARY KEY,
    chamber TEXT NOT NULL CHECK (chamber IN ('house', 'senate')),
    congress INTEGER NOT NULL, session INTEGER NOT NULL, number INTEGER NOT NULL,
    vote_date TEXT NOT NULL, vote_time TEXT,
    question TEXT, description TEXT,
    category TEXT NOT NULL CHECK (category IN {CATEGORIES}),
    result TEXT, requires TEXT,
    bill_id TEXT, nomination TEXT, amendment TEXT,
    yea INTEGER, nay INTEGER, present INTEGER, not_voting INTEGER,
    source_url TEXT NOT NULL,
    UNIQUE (chamber, congress, session, number)
);
CREATE INDEX IF NOT EXISTS roll_calls_date ON roll_calls(vote_date);
CREATE INDEX IF NOT EXISTS roll_calls_bill ON roll_calls(bill_id);
CREATE TABLE IF NOT EXISTS votes (
    roll_call_id TEXT NOT NULL REFERENCES roll_calls(id),
    bioguide_id TEXT NOT NULL,
    position TEXT NOT NULL CHECK (position IN {POSITIONS}),
    choice TEXT,
    party TEXT,
    PRIMARY KEY (roll_call_id, bioguide_id)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS votes_member ON votes(bioguide_id);
CREATE TABLE IF NOT EXISTS crawl_runs (
    id INTEGER PRIMARY KEY, job TEXT NOT NULL,
    started_at TEXT NOT NULL, finished_at TEXT, status TEXT NOT NULL DEFAULT 'running',
    requests INTEGER DEFAULT 0, added INTEGER DEFAULT 0, note TEXT
);
CREATE TABLE IF NOT EXISTS source_state (
    source TEXT PRIMARY KEY, paused_until TEXT, failures INTEGER NOT NULL DEFAULT 0, last_error TEXT
);
CREATE TABLE IF NOT EXISTS ptr_filings (
    filing_id TEXT PRIMARY KEY, year INTEGER NOT NULL,
    chamber TEXT NOT NULL DEFAULT 'house' CHECK (chamber IN ('house', 'senate')),
    first_name TEXT, last_name TEXT, state_district TEXT, bioguide_id TEXT,
    filing_date TEXT, status TEXT NOT NULL DEFAULT 'listed', trades INTEGER, source_url TEXT NOT NULL,
    error TEXT, read_by TEXT, title TEXT, parser INTEGER
);
CREATE TABLE IF NOT EXISTS stock_trades (
    filing_id TEXT NOT NULL REFERENCES ptr_filings(filing_id),
    seq INTEGER NOT NULL,
    bioguide_id TEXT,
    owner TEXT, asset TEXT NOT NULL, asset_type TEXT, ticker TEXT,
    transaction_type TEXT NOT NULL, trade_date TEXT, notified_date TEXT,
    amount_min INTEGER, amount_max INTEGER, change TEXT, replaced_by TEXT,
    PRIMARY KEY (filing_id, seq)
);
CREATE INDEX IF NOT EXISTS stock_trades_member ON stock_trades(bioguide_id, trade_date);
CREATE INDEX IF NOT EXISTS stock_trades_ticker ON stock_trades(ticker);
CREATE TABLE IF NOT EXISTS stock_prices (
    ticker TEXT NOT NULL, day TEXT NOT NULL, close REAL NOT NULL, PRIMARY KEY (ticker, day)
);
CREATE TABLE IF NOT EXISTS price_tickers (
    ticker TEXT PRIMARY KEY, status TEXT NOT NULL, first_day TEXT, last_day TEXT, checked_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trade_returns (
    filing_id TEXT NOT NULL, seq INTEGER NOT NULL, ticker TEXT NOT NULL, base_day TEXT NOT NULL, base_price REAL,
    r30 REAL, s30 REAL, r91 REAL, s91 REAL, r182 REAL, s182 REAL,
    PRIMARY KEY (filing_id, seq)
);
CREATE TABLE IF NOT EXISTS annual_filings (
    filing_id TEXT PRIMARY KEY, report_year INTEGER NOT NULL, report_type TEXT NOT NULL,
    first_name TEXT, last_name TEXT, state_district TEXT, bioguide_id TEXT,
    filing_date TEXT, status TEXT NOT NULL, source_url TEXT NOT NULL, error TEXT
);
CREATE INDEX IF NOT EXISTS annual_filings_member ON annual_filings(bioguide_id, report_year);
CREATE TABLE IF NOT EXISTS annual_assets (
    filing_id TEXT NOT NULL REFERENCES annual_filings(filing_id), seq INTEGER NOT NULL,
    owner TEXT, asset TEXT, asset_type TEXT, ticker TEXT, account TEXT,
    value_min INTEGER, value_max INTEGER, value_text TEXT, income_min INTEGER, income_max INTEGER,
    PRIMARY KEY (filing_id, seq)
);
CREATE TABLE IF NOT EXISTS annual_debts (
    filing_id TEXT NOT NULL REFERENCES annual_filings(filing_id), seq INTEGER NOT NULL,
    owner TEXT, creditor TEXT, debt_type TEXT, incurred TEXT,
    amount_min INTEGER, amount_max INTEGER, amount_text TEXT,
    PRIMARY KEY (filing_id, seq)
);
CREATE TABLE IF NOT EXISTS senate_ptr_listing (
    id INTEGER PRIMARY KEY CHECK (id = 1), listed_through TEXT NOT NULL
);
"""

ADDED_COLUMNS = (
    ("ptr_filings", "chamber", "TEXT NOT NULL DEFAULT 'house' CHECK (chamber IN ('house', 'senate'))"),
    ("ptr_filings", "error", "TEXT"),
    ("annual_filings", "read_by", "TEXT"),
    ("ptr_filings", "read_by", "TEXT"),
    ("ptr_filings", "title", "TEXT"),
    ("ptr_filings", "parser", "INTEGER"),
    ("stock_trades", "change", "TEXT"),
    ("stock_trades", "replaced_by", "TEXT"),
    ("bills", "authority_statement", "TEXT"),
    ("terms", "how", "TEXT"),
    ("terms", "end_type", "TEXT"),
    ("terms", "senate_class", "INTEGER"),
    ("terms", "state_rank", "TEXT"),
    ("terms", "website", "TEXT"),
    ("terms", "contact_form", "TEXT"),
    ("terms", "phone", "TEXT"),
    ("terms", "office", "TEXT"),
)

LAW_TYPES = "('hr', 's', 'hjres', 'sjres')"
HAS_COSPONSOR = "EXISTS (SELECT 1 FROM bill_cosponsors c WHERE c.bill_id = b.id AND c.withdrawn_date IS NULL)"
CROSS_PARTY = (
    "EXISTS (SELECT 1 FROM bill_cosponsors c JOIN members m ON m.bioguide_id = c.bioguide_id"
    " WHERE c.bill_id = b.id AND c.withdrawn_date IS NULL AND m.party != s.party)"
)

VIEWS = f"""
DROP VIEW IF EXISTS member_profile;
CREATE VIEW member_profile AS
SELECT m.bioguide_id, m.full_name, m.party, m.state, m.district, m.chamber, m.in_office, m.photo_url,
       t.website, t.contact_form, t.phone, t.office, t.senate_class, t.state_rank, t.how AS took_seat_by,
       t.start_date AS term_start, t.end_date AS term_end,
       CAST(substr(t.end_date, 1, 4) AS INTEGER) - (substr(t.end_date, 6, 2) = '01') AS seat_election_year,
       (SELECT MIN(start_date) FROM terms a WHERE a.bioguide_id = m.bioguide_id) AS first_took_office,
       (SELECT MIN(start_date) FROM terms a WHERE a.bioguide_id = m.bioguide_id AND a.chamber = t.chamber)
           AS in_chamber_since,
       (SELECT COUNT(*) FROM terms a WHERE a.bioguide_id = m.bioguide_id AND a.chamber = t.chamber) AS terms_in_chamber
FROM members m
JOIN terms t ON t.bioguide_id = m.bioguide_id
 AND t.start_date = (SELECT MAX(start_date) FROM terms x WHERE x.bioguide_id = m.bioguide_id);

DROP VIEW IF EXISTS party_majority;
CREATE VIEW party_majority AS
SELECT roll_call_id, party,
       CASE WHEN SUM(position = 'yea') > SUM(position = 'nay') THEN 'yea'
            WHEN SUM(position = 'nay') > SUM(position = 'yea') THEN 'nay' END AS majority
FROM votes WHERE party IS NOT NULL GROUP BY roll_call_id, party;

DROP VIEW IF EXISTS member_vote_stats;
CREATE VIEW member_vote_stats AS
SELECT v.bioguide_id,
       COUNT(*) AS roll_calls,
       SUM(v.position = 'not_voting') AS missed,
       ROUND(100.0 * SUM(v.position = 'not_voting') / COUNT(*), 1) AS missed_pct,
       SUM(v.position IN ('yea', 'nay') AND pm.majority IS NOT NULL) AS party_line_chances,
       ROUND(100.0 * SUM(v.position = pm.majority)
             / NULLIF(SUM(v.position IN ('yea', 'nay') AND pm.majority IS NOT NULL), 0), 1) AS with_party_pct
FROM votes v
JOIN roll_calls r ON r.id = v.roll_call_id
LEFT JOIN party_majority pm ON pm.roll_call_id = v.roll_call_id AND pm.party = v.party
WHERE r.category NOT IN ('quorum', 'election')
GROUP BY v.bioguide_id;

DROP VIEW IF EXISTS member_bill_stats;
CREATE VIEW member_bill_stats AS
SELECT b.sponsor_id AS bioguide_id,
       COUNT(*) AS sponsored,
       SUM(b.became_law_date IS NOT NULL) AS became_law,
       SUM(b.passed_house_date IS NOT NULL OR b.passed_senate_date IS NOT NULL) AS passed_a_chamber,
       SUM({HAS_COSPONSOR}) AS with_cosponsors,
       SUM({CROSS_PARTY}) AS bipartisan,
       ROUND(100.0 * SUM({CROSS_PARTY}) / NULLIF(SUM({HAS_COSPONSOR}), 0), 1) AS bipartisan_pct
FROM bills b JOIN members s ON s.bioguide_id = b.sponsor_id
WHERE b.bill_type IN {LAW_TYPES}
GROUP BY b.sponsor_id;

DROP VIEW IF EXISTS member_scorecard;
CREATE VIEW member_scorecard AS
SELECT m.bioguide_id, m.full_name, m.party, m.state, m.district, m.chamber, m.photo_url,
       vs.roll_calls, vs.missed_pct, vs.with_party_pct,
       COALESCE(bs.sponsored, 0) AS sponsored, COALESCE(bs.became_law, 0) AS became_law,
       bs.bipartisan_pct
FROM members m
LEFT JOIN member_vote_stats vs ON vs.bioguide_id = m.bioguide_id
LEFT JOIN member_bill_stats bs ON bs.bioguide_id = m.bioguide_id
WHERE m.in_office = 1;

DROP VIEW IF EXISTS daily_activity;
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

DROP VIEW IF EXISTS current_trades;
CREATE VIEW current_trades AS
SELECT * FROM stock_trades WHERE replaced_by IS NULL AND COALESCE(change, '') <> 'Deleted';

DROP VIEW IF EXISTS trade_scores;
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

DROP VIEW IF EXISTS member_trade_performance;
CREATE VIEW member_trade_performance AS
SELECT bioguide_id,
       COUNT(score_91) AS scored,
       SUM(transaction_type = 'purchase' AND score_91 IS NOT NULL) AS buys_scored,
       SUM(transaction_type <> 'purchase' AND score_91 IS NOT NULL) AS sales_scored,
       ROUND(AVG(score_91), 1) AS avg_score_3m,
       ROUND(SUM(score_91 * amount_mid) / SUM(CASE WHEN score_91 IS NOT NULL THEN amount_mid END), 1) AS dollar_score_3m,
       ROUND(100.0 * SUM(score_91 > 0) / COUNT(score_91), 1) AS hit_rate_3m,
       ROUND(AVG(CASE WHEN transaction_type = 'purchase' THEN score_91 END), 1) AS buys_avg_3m,
       ROUND(AVG(CASE WHEN transaction_type <> 'purchase' THEN score_91 END), 1) AS sales_avg_3m,
       COUNT(score_182) AS scored_6m, ROUND(AVG(score_182), 1) AS avg_score_6m
FROM trade_scores WHERE bioguide_id IS NOT NULL GROUP BY bioguide_id;

DROP VIEW IF EXISTS member_net_worth;
DROP VIEW IF EXISTS annual_net_worth;
CREATE VIEW annual_net_worth AS
WITH a AS (
    SELECT filing_id, COUNT(*) AS assets, SUM(value_min) AS lo, SUM(COALESCE(value_max, value_min)) AS hi,
           SUM(value_min IS NOT NULL AND value_max IS NULL) AS open_ended, SUM(value_min IS NULL) AS no_value
    FROM annual_assets GROUP BY filing_id
), d AS (
    SELECT filing_id, COUNT(*) AS debts, SUM(amount_min) AS lo, SUM(COALESCE(amount_max, amount_min)) AS hi,
           SUM(amount_max IS NULL) AS open_ended
    FROM annual_debts GROUP BY filing_id
)
SELECT f.filing_id, f.bioguide_id, f.report_year, f.filing_date, f.source_url,
       COALESCE(a.assets, 0) AS assets, COALESCE(d.debts, 0) AS debts,
       COALESCE(a.lo, 0) AS assets_low, COALESCE(a.hi, 0) AS assets_high,
       COALESCE(d.lo, 0) AS debts_low, COALESCE(d.hi, 0) AS debts_high,
       COALESCE(a.lo, 0) - COALESCE(d.hi, 0) AS net_low,
       (COALESCE(a.lo, 0) + COALESCE(a.hi, 0) - COALESCE(d.lo, 0) - COALESCE(d.hi, 0)) / 2 AS net_mid,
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
) WHERE newest = 1;

DROP VIEW IF EXISTS member_trade_stats;
CREATE VIEW member_trade_stats AS
SELECT bioguide_id, COUNT(*) AS trades,
       SUM(transaction_type = 'purchase') AS purchases,
       SUM(transaction_type IN ('sale', 'sale_partial')) AS sales,
       SUM(amount_min) AS total_min, SUM(amount_max) AS total_max,
       MAX(trade_date) AS last_trade,
       ROUND(AVG(julianday(notified_date) - julianday(trade_date)), 1) AS avg_days_to_report,
       SUM(julianday(notified_date) - julianday(trade_date) > 45) AS reported_late
FROM current_trades WHERE bioguide_id IS NOT NULL GROUP BY bioguide_id;
"""


STAMP = "%Y-%m-%dT%H:%M:%SZ"


def now():
    return datetime.now(timezone.utc).strftime(STAMP)


def utc_stamp(value):
    value = (value or "").strip()
    if not value:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return f"{value}T23:59:59Z"
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime(STAMP)


def migrate(conn):
    for table, column, decl in ADDED_COLUMNS:
        if column not in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
    for table, column in (
        ("bill_files", "listed_modified"),
        ("bill_files", "fetched_modified"),
        ("bills", "source_modified"),
    ):
        conn.execute(
            f"UPDATE {table} SET {column} = CASE length({column}) WHEN 16 THEN {column} || ':00Z'"
            f" ELSE {column} || 'T23:59:59Z' END WHERE length({column}) IN (10, 16)"
        )
    conn.commit()


def connect(path=None):
    path = path or DB_PATH
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=60)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(TABLES)
    migrate(conn)
    conn.execute("CREATE INDEX IF NOT EXISTS ptr_filings_chamber ON ptr_filings(chamber, status)")
    conn.executescript(VIEWS)
    return conn
