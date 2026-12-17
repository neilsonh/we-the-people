import { database } from "./db";
import { completeQuarters, type Quarter } from "./lobbying";

export const REPORTS = `reports as (
  select distinct on (registrant_id, client_id, filing_year, filing_period)
    filing_uuid, registrant_id, registrant_name, client_id, client_name, client_description, client_state,
    filing_year as year,
    case filing_period when 'first_quarter' then 1 when 'second_quarter' then 2 when 'third_quarter' then 3 else 4 end as q,
    income, expenses, coalesce(income, expenses, 0)::float as amount, document_url, posted_at
  from lobbying_filings
  where filing_type not in ('RR', 'RA')
  order by registrant_id, client_id, filing_year, filing_period, posted_at desc
)`;

type Named = { name: string; amount: number; count: number };
type BillRef = { id: string; type: string; number: number; title: string; count: number };
type Lobbyist = { name: string; position: string | null };

export type LobbyingOverview = {
  quarters: Quarter[];
  latest: Quarter | null;
  totals: { amount: number; clients: number; firms: number; bills: number };
  clients: Named[];
  firms: (Named & { id: number })[];
  bills: BillRef[];
  issues: { issue: string; count: number }[];
};

const QUARTERS = `select year, q, count(*)::int as reports, sum(amount)::float as amount from reports group by 1, 2 order by 1, 2`;

export async function loadLobbyingOverview(): Promise<LobbyingOverview> {
  const db = database();
  const quarters = (await db.query<Quarter>(`with ${REPORTS} ${QUARTERS}`)).rows;
  const complete = completeQuarters(quarters);
  const latest = complete.at(-1) ?? null;
  if (!latest) return { quarters: [], latest: null, totals: { amount: 0, clients: 0, firms: 0, bills: 0 }, clients: [], firms: [], bills: [], issues: [] };
  const args = [latest.year, latest.q];
  const now = `with ${REPORTS}, now as (select * from reports where year = $1 and q = $2)`;
  const [totals, clients, firms, bills, issues] = await Promise.all([
    db.query(
      `${now} select sum(amount)::float as amount, count(distinct client_name)::int as clients,
         count(distinct registrant_id) filter (where income is not null)::int as firms,
         (select count(distinct bill_id)::int from lobbying_bills join now using (filing_uuid)) as bills from now`,
      args,
    ),
    db.query<Named>(
      `${now} select client_name as name, sum(amount)::float as amount, count(distinct registrant_id)::int as count
       from now group by 1 order by 2 desc, 1 limit 12`,
      args,
    ),
    db.query<Named & { id: number }>(
      `${now} select registrant_id as id, min(registrant_name) as name, sum(income)::float as amount, count(distinct client_name)::int as count
       from now where income is not null group by 1 order by 3 desc, 2 limit 12`,
      args,
    ),
    db.query<BillRef>(
      `${now} select b.id, b.bill_type as type, b.number, b.title, count(distinct now.client_name)::int as count
       from lobbying_bills l join now using (filing_uuid) join bills b on b.id = l.bill_id
       group by 1, 2, 3, 4 order by 5 desc, 1 limit 10`,
      args,
    ),
    db.query<{ issue: string; count: number }>(
      `${now} select a.issue, count(distinct now.client_name)::int as count
       from lobbying_activities a join now using (filing_uuid) where a.issue is not null
       group by 1 order by 2 desc limit 10`,
      args,
    ),
  ]);
  return {
    quarters: complete,
    latest,
    totals: totals.rows[0],
    clients: clients.rows,
    firms: firms.rows,
    bills: bills.rows,
    issues: issues.rows,
  };
}

export type ClientPage = {
  name: string;
  description: string | null;
  state: string | null;
  quarters: Quarter[];
  total: number;
  reports: { year: number; q: number; firm: string; firmId: number; amount: number; inHouse: boolean; url: string | null }[];
  firms: (Named & { id: number; inHouse: boolean })[];
  bills: BillRef[];
  issues: { issue: string; count: number }[];
  contacted: { name: string; count: number }[];
  lobbyists: Lobbyist[];
  billCount: number;
  lobbyistCount: number;
};

export async function loadClient(name: string): Promise<ClientPage | null> {
  const db = database();
  const mine = `with ${REPORTS}, mine as (select * from reports where client_name = $1)`;
  const [about, quarters, reports, firms, bills, issues, contacted, lobbyists, counts] = await Promise.all([
    db.query(`${mine} select client_description as description, client_state as state from mine order by posted_at desc limit 1`, [name]),
    db.query<Quarter>(`${mine} select year, q, count(*)::int as reports, sum(amount)::float as amount from mine group by 1, 2 order by 1, 2`, [name]),
    db.query(
      `${mine} select year, q, registrant_name as firm, registrant_id as "firmId", amount, income is null and expenses is not null as "inHouse", document_url as url
       from mine order by year desc, q desc, amount desc`,
      [name],
    ),
    db.query(
      `${mine} select registrant_id as id, min(registrant_name) as name, sum(amount)::float as amount, count(*)::int as count,
         bool_or(income is null and expenses is not null) as "inHouse"
       from mine group by 1 order by 3 desc, 2`,
      [name],
    ),
    db.query<BillRef>(
      `${mine} select b.id, b.bill_type as type, b.number, b.title, count(distinct mine.filing_uuid)::int as count
       from lobbying_bills l join mine using (filing_uuid) join bills b on b.id = l.bill_id
       group by 1, 2, 3, 4 order by 5 desc, 1 limit 40`,
      [name],
    ),
    db.query(
      `${mine} select a.issue, count(distinct mine.filing_uuid)::int as count from lobbying_activities a join mine using (filing_uuid)
       where a.issue is not null group by 1 order by 2 desc`,
      [name],
    ),
    db.query(
      `${mine} select t.name, count(distinct mine.filing_uuid)::int as count from lobbying_activity_targets t join mine using (filing_uuid)
       group by 1 order by 2 desc, 1 limit 12`,
      [name],
    ),
    db.query<Lobbyist>(
      `${mine} select l.name, max(nullif(l.covered_position, '')) as position from lobbying_activity_lobbyists l join mine using (filing_uuid)
       group by 1 order by (max(nullif(l.covered_position, '')) is null), 1 limit 60`,
      [name],
    ),
    db.query(
      `${mine} select (select count(distinct bill_id)::int from lobbying_bills join mine using (filing_uuid)) as "billCount",
         (select count(distinct name)::int from lobbying_activity_lobbyists join mine using (filing_uuid)) as "lobbyistCount"`,
      [name],
    ),
  ]);
  if (!reports.rows.length) return null;
  return {
    name,
    ...about.rows[0],
    quarters: quarters.rows,
    total: quarters.rows.reduce((sum, x) => sum + x.amount, 0),
    reports: reports.rows,
    firms: firms.rows,
    bills: bills.rows,
    issues: issues.rows,
    contacted: contacted.rows,
    lobbyists: lobbyists.rows,
    ...counts.rows[0],
  };
}

export type FirmPage = {
  id: number;
  name: string;
  description: string | null;
  quarters: Quarter[];
  total: number;
  clients: Named[];
  bills: BillRef[];
  lobbyists: Lobbyist[];
  billCount: number;
  lobbyistCount: number;
};

export async function loadFirm(id: number): Promise<FirmPage | null> {
  const db = database();
  const mine = `with ${REPORTS}, mine as (select * from reports where registrant_id = $1)`;
  const [about, quarters, clients, bills, lobbyists, counts] = await Promise.all([
    db.query(
      `select registrant_name as name, registrant_description as description from lobbying_filings where registrant_id = $1 order by posted_at desc limit 1`,
      [id],
    ),
    db.query<Quarter>(`${mine} select year, q, count(*)::int as reports, sum(amount)::float as amount from mine group by 1, 2 order by 1, 2`, [id]),
    db.query<Named>(
      `${mine} select client_name as name, sum(amount)::float as amount, count(*)::int as count from mine group by 1 order by 2 desc, 1`,
      [id],
    ),
    db.query<BillRef>(
      `${mine} select b.id, b.bill_type as type, b.number, b.title, count(distinct mine.client_name)::int as count
       from lobbying_bills l join mine using (filing_uuid) join bills b on b.id = l.bill_id
       group by 1, 2, 3, 4 order by 5 desc, 1 limit 25`,
      [id],
    ),
    db.query<Lobbyist>(
      `${mine} select l.name, max(nullif(l.covered_position, '')) as position from lobbying_activity_lobbyists l join mine using (filing_uuid)
       group by 1 order by (max(nullif(l.covered_position, '')) is null), 1 limit 80`,
      [id],
    ),
    db.query(
      `${mine} select (select count(distinct bill_id)::int from lobbying_bills join mine using (filing_uuid)) as "billCount",
         (select count(distinct name)::int from lobbying_activity_lobbyists join mine using (filing_uuid)) as "lobbyistCount"`,
      [id],
    ),
  ]);
  if (!about.rows.length) return null;
  return {
    id,
    ...about.rows[0],
    quarters: quarters.rows,
    total: quarters.rows.reduce((sum, x) => sum + x.amount, 0),
    clients: clients.rows,
    bills: bills.rows,
    lobbyists: lobbyists.rows,
    ...counts.rows[0],
  };
}
