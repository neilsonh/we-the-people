import { database } from "./db";

export type Giver = { id: string; name: string; org: string | null; amount: number; gifts: number };

export type Cycle = {
  cycle: number;
  through: string | null;
  raised: number;
  spent: number;
  cash: number;
  debts: number;
  sources: { label: string; amount: number }[];
  givers: Giver[];
  giverCount: number;
  giverTotal: number;
  outside: { support: number; oppose: number; supporters: Giver[]; opponents: Giver[] };
};

const SOURCES: [string, string][] = [
  ["individual_contributions", "Individuals"],
  ["pac_contributions", "PACs"],
  ["party_contributions", "Party"],
  ["own_money", "Their own money and loans"],
  ["from_authorized", "Transfers from their other committees"],
];

const GIFTS = `transaction_type in ('24K', '24Z') and coalesce(memo_code, '') <> 'X'`;

function givers(type: string) {
  return `select c.cycle, c.cmte_id as id, coalesce(min(m.name), c.cmte_id) as name, min(case when upper(m.connected_org) in ('', 'NONE', 'N/A', 'NA') then null else m.connected_org end) as org,
       sum(c.amount)::float as amount, count(*)::int as gifts
     from campaign_contributions c join member_fec_ids f on f.fec_id = c.cand_id
     left join campaign_committees m on m.cmte_id = c.cmte_id and m.cycle = c.cycle
     where f.bioguide_id = $1 and ${type} and coalesce(c.memo_code, '') <> 'X'
     group by 1, 2`;
}

export async function loadCampaign(bioguideId: string): Promise<Cycle[]> {
  const db = database();
  const [totals, gifts, support, oppose] = await Promise.all([
    db.query(
      `select m.*, t.from_authorized from member_campaign_money m
       left join campaign_totals t on t.cand_id = m.cand_id and t.cycle = m.cycle
       where m.bioguide_id = $1 order by m.cycle desc`,
      [bioguideId],
    ),
    db.query<Giver & { cycle: number }>(givers(GIFTS), [bioguideId]),
    db.query<Giver & { cycle: number }>(givers(`c.transaction_type = '24E'`), [bioguideId]),
    db.query<Giver & { cycle: number }>(givers(`c.transaction_type = '24A'`), [bioguideId]),
  ]);
  const byCycle = (rows: (Giver & { cycle: number })[], cycle: number) =>
    rows.filter((r) => r.cycle === cycle).sort((a, b) => b.amount - a.amount || a.name.localeCompare(b.name));
  const sum = (rows: Giver[]) => rows.reduce((total, r) => total + r.amount, 0);
  return totals.rows.map((t) => {
    const raised = Number(t.receipts ?? 0);
    const sources = SOURCES.map(([key, label]) => ({ label, amount: Number(t[key] ?? 0) }));
    const other = raised - sources.reduce((total, s) => total + s.amount, 0);
    const cycleGivers = byCycle(gifts.rows, t.cycle);
    const supporters = byCycle(support.rows, t.cycle);
    const opponents = byCycle(oppose.rows, t.cycle);
    return {
      cycle: t.cycle,
      through: t.coverage_end,
      raised,
      spent: Number(t.disbursements ?? 0),
      cash: Number(t.cash_end ?? 0),
      debts: Number(t.debts ?? 0),
      sources: [...sources, ...(other > 1 ? [{ label: "Other", amount: other }] : [])].filter((s) => s.amount > 0),
      givers: cycleGivers.slice(0, 20),
      giverCount: cycleGivers.length,
      giverTotal: sum(cycleGivers),
      outside: { support: sum(supporters), oppose: sum(opponents), supporters: supporters.slice(0, 5), opponents: opponents.slice(0, 5) },
    };
  });
}
