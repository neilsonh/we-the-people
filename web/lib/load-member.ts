import { database } from "./db";

export const OWNERS: Record<string, string> = {
  "": "Self",
  SP: "Spouse",
  JT: "Joint",
  DC: "Child",
  self: "Self",
  spouse: "Spouse",
  joint: "Joint",
  dependent: "Child",
};

export const ASSET_TYPES: Record<string, string> = {
  ST: "Stocks",
  MF: "Mutual funds",
  EF: "ETFs",
  BA: "Bank accounts",
  GS: "Government bonds",
  RP: "Real estate",
  OL: "Private businesses",
  OI: "Private holdings",
  OT: "Other",
  CS: "Corporate bonds",
  PE: "Pensions",
  OP: "Options",
  HE: "Hedge and private funds",
  HN: "Hedge and private funds",
  "5F": "529 plans",
  "5P": "529 plans",
  "5C": "529 plans",
  WU: "Life insurance",
  VI: "Life insurance",
  IH: "IRAs",
  IR: "IRAs",
  "4K": "401(k)s",
  DB: "Pensions",
  PS: "Private stock",
  FN: "Annuities",
  VA: "Annuities",
  FA: "Farms",
  DO: "Money owed to them",
  CT: "Crypto",
  RE: "REITs",
  RF: "REITs",
  EQ: "Blind trusts",
  TR: "Trusts",
  AB: "Asset-backed securities",
  CO: "Collectibles",
  MO: "Mineral rights",
  IP: "Intellectual property",
  PM: "Precious metals",
  RS: "Restricted stock",
  ET: "Exchange-traded notes",
  SA: "Stock appreciation rights",
  DS: "Statutory trusts",
  MA: "Managed accounts",
  BK: "Brokerage accounts",
};

export function assetType(code: string) {
  if (ASSET_TYPES[code]) return ASSET_TYPES[code];
  if (!code) return "";
  const text = code.replace(/^(Retirement Plans|Business Entity|Investment Fund|Education Savings Plans|Life Insurance|Personal Property|Deferred Compensation|Trust|Annuity) /, "");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export type Committee = { id: string; name: string; title: string | null; side: string | null; rank: number | null; subcommittees: { name: string; title: string | null }[] };

export async function loadCommittees(bioguideId: string): Promise<Committee[]> {
  const { rows } = await database().query<{ id: string; parent: string | null; name: string; title: string | null; side: string | null; rank: number | null }>(
    `select c.id, c.parent_id as parent, c.name, nullif(cm.title, '') as title, cm.side, cm.rank
     from committee_members cm join committees c on c.id = cm.committee_id
     where cm.bioguide_id = $1 order by c.parent_id nulls first, cm.rank nulls last, c.name`,
    [bioguideId],
  );
  const top = new Map<string, Committee>();
  for (const row of rows.filter((r) => !r.parent)) {
    top.set(row.id, { id: row.id, name: row.name, title: row.title, side: row.side, rank: row.rank, subcommittees: [] });
  }
  for (const row of rows.filter((r) => r.parent)) {
    top.get(row.parent!)?.subcommittees.push({ name: row.name, title: row.title });
  }
  const weight = (c: Committee) => (c.title ? 0 : 1) + (c.subcommittees.some((s) => s.title) ? 0 : 0.5);
  return [...top.values()].sort((a, b) => weight(a) - weight(b) || a.name.localeCompare(b.name));
}

export function committeeName(name: string) {
  return name.replace(/^(Senate|House|Joint) (Select |Special |Permanent Select )?Committee on (the )?/, "").replace(/^(Senate|House) /, "");
}

export type TradeRow = {
  date: string | null;
  notified: string | null;
  asset: string;
  ticker: string | null;
  kind: string;
  owner: string;
  min: number | null;
  max: number | null;
  score91: number | null;
};

export type TradeSummary = {
  trades: number;
  purchases: number;
  sales: number;
  totalMin: number | null;
  totalMax: number | null;
  late: number | null;
  avgDays: number | null;
  hitRate: number | null;
  avgScore: number | null;
  scored: number | null;
  topTickers: { ticker: string; trades: number; min: number }[];
  byYear: { year: string; trades: number; min: number }[];
};

export async function loadTrades(bioguideId: string): Promise<{ summary: TradeSummary; rows: TradeRow[] }> {
  const db = database();
  const [stats, rows, tickers, years] = await Promise.all([
    db.query(
      `select s.trades, s.purchases, s.sales, s.total_min::float as "totalMin", s.total_max::float as "totalMax",
              s.reported_late as late, s.avg_days_to_report::float as "avgDays",
              p.hit_rate_3m as "hitRate", p.avg_score_3m as "avgScore", p.scored
       from member_trade_stats s left join member_trade_performance p using (bioguide_id) where s.bioguide_id = $1`,
      [bioguideId],
    ),
    db.query<TradeRow>(
      `select t.trade_date as date, t.notified_date as notified, t.asset, nullif(t.ticker, '') as ticker,
              t.transaction_type as kind, coalesce(t.owner, '') as owner, t.amount_min as min, t.amount_max as max,
              s.score_91 as score91
       from current_trades t left join trade_scores s on s.filing_id = t.filing_id and s.seq = t.seq
       where t.bioguide_id = $1 order by t.trade_date desc nulls last, t.seq limit 400`,
      [bioguideId],
    ),
    db.query<{ ticker: string; trades: number; min: number }>(
      `select ticker, count(*)::int as trades, sum(amount_min)::float as min from current_trades
       where bioguide_id = $1 and coalesce(ticker, '') <> '' group by 1 order by 2 desc, 3 desc limit 6`,
      [bioguideId],
    ),
    db.query<{ year: string; trades: number; min: number }>(
      `select left(trade_date, 4) as year, count(*)::int as trades, sum(amount_min)::float as min from current_trades
       where bioguide_id = $1 and trade_date is not null group by 1 order by 1`,
      [bioguideId],
    ),
  ]);
  const s = stats.rows[0] ?? {};
  return {
    summary: {
      trades: s.trades ?? 0,
      purchases: s.purchases ?? 0,
      sales: s.sales ?? 0,
      totalMin: s.totalMin ?? null,
      totalMax: s.totalMax ?? null,
      late: s.late ?? null,
      avgDays: s.avgDays ?? null,
      hitRate: s.hitRate ?? null,
      avgScore: s.avgScore ?? null,
      scored: s.scored ?? null,
      topTickers: tickers.rows,
      byYear: years.rows,
    },
    rows: rows.rows,
  };
}

export type WorthYear = { year: number; low: number; mid: number; high: number; filed: string; url: string | null };
export type Holding = { name: string; type: string; owner: string; min: number | null; max: number | null; text: string | null; incomeMin: number | null };
export type Debt = { creditor: string; type: string | null; owner: string; min: number | null; max: number | null; text: string | null };

export async function loadNetWorth(bioguideId: string) {
  const db = database();
  const years = await db.query<WorthYear & { filingId: string }>(
    `select report_year as year, net_low::float as low, net_mid::float as mid, net_high::float as high,
            filing_date as filed, source_url as url, filing_id as "filingId"
     from member_net_worth where bioguide_id = $1 order by report_year`,
    [bioguideId],
  );
  const newest = years.rows.at(-1);
  if (!newest) return { years: [], assets: [], debts: [], byType: [] };
  const [assets, debts, byType] = await Promise.all([
    db.query<Holding>(
      `select asset as name, coalesce(asset_type, '') as type, coalesce(owner, '') as owner, value_min as min, value_max as max,
              value_text as text, income_min as "incomeMin"
       from annual_assets where filing_id = $1 order by coalesce(value_max, value_min) desc nulls last, value_min desc nulls last, seq`,
      [newest.filingId],
    ),
    db.query<Debt>(
      `select creditor, debt_type as type, coalesce(owner, '') as owner, amount_min as min, amount_max as max, amount_text as text
       from annual_debts where filing_id = $1 order by coalesce(amount_max, amount_min) desc nulls last, seq`,
      [newest.filingId],
    ),
    db.query<{ type: string; holdings: number; min: number; max: number }>(
      `select coalesce(asset_type, '') as type, count(*)::int as holdings,
              coalesce(sum(value_min), 0)::float as min, coalesce(sum(coalesce(value_max, value_min)), 0)::float as max
       from annual_assets where filing_id = $1 group by 1 order by 4 desc, 3 desc`,
      [newest.filingId],
    ),
  ]);
  return { years: years.rows.map((y) => ({ year: y.year, low: y.low, mid: y.mid, high: y.high, filed: y.filed, url: y.url })), assets: assets.rows, debts: debts.rows, byType: byType.rows };
}

export type BillRow = {
  id: string;
  congress: number;
  type: string;
  number: number;
  title: string;
  introduced: string | null;
  policy: string | null;
  latest: string | null;
  latestDate: string | null;
  stage: "law" | "president" | "passed both" | "passed one" | "introduced" | "vetoed";
  cosponsors: number;
  bipartisan: boolean;
  url: string | null;
};

export async function loadBills(bioguideId: string): Promise<BillRow[]> {
  const { rows } = await database().query<BillRow>(
    `select b.id, b.congress, b.bill_type as type, b.number, coalesce(nullif(b.short_title, ''), b.title) as title,
            b.introduced_date as introduced, b.policy_area as policy, b.latest_action as latest,
            b.latest_action_date as "latestDate", b.url,
            case when b.became_law_date is not null then 'law'
                 when b.vetoed_date is not null then 'vetoed'
                 when b.to_president_date is not null then 'president'
                 when b.passed_house_date is not null and b.passed_senate_date is not null then 'passed both'
                 when b.passed_house_date is not null or b.passed_senate_date is not null then 'passed one'
                 else 'introduced' end as stage,
            (select count(*) from bill_cosponsors c where c.bill_id = b.id)::int as cosponsors,
            exists (select 1 from bill_cosponsors c join members m on m.bioguide_id = c.bioguide_id
                    where c.bill_id = b.id and m.party is distinct from sp.party and m.party in ('D', 'R')) as bipartisan
     from bills b left join members sp on sp.bioguide_id = b.sponsor_id
     where b.sponsor_id = $1
     order by b.congress desc, b.introduced_date desc nulls last limit 500`,
    [bioguideId],
  );
  return rows;
}

export type VoteRow = {
  id: string;
  date: string;
  chamber: string;
  question: string;
  what: string | null;
  result: string | null;
  position: string;
  majority: string | null;
  billId: string | null;
  yea: number;
  nay: number;
};

export async function loadVotes(bioguideId: string): Promise<VoteRow[]> {
  const { rows } = await database().query<VoteRow>(
    `select r.id, r.vote_date as date, r.chamber, r.question, nullif(r.description, '') as what, r.result,
            v.position, pm.majority, r.bill_id as "billId", r.yea, r.nay
     from votes v join roll_calls r on r.id = v.roll_call_id
     left join party_majority pm on pm.roll_call_id = v.roll_call_id and pm.party = v.party
     where v.bioguide_id = $1 order by r.vote_date desc, r.vote_time desc nulls last, r.number desc limit 300`,
    [bioguideId],
  );
  return rows;
}
