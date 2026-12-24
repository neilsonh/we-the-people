import { database } from "./db";
import { loadNowRules, type RuleRow } from "./load-rules";
import { didPass } from "./legislation";

export type Passed = {
  id: string;
  date: string;
  chamber: string;
  billId: string;
  inDatabase: boolean;
  law: boolean;
  title: string;
  officialTitle: string;
  yea: number | null;
  nay: number | null;
  how: string | null;
};

export type Meeting = {
  id: string;
  date: string;
  congress: number;
  chamber: string;
  title: string;
  closed: boolean;
  committees: { id: string; name: string }[];
  bills: { id: string; title: string }[];
};

export type Now = {
  updated: string | null;
  paused: string[];
  passed: Passed[];
  laws: { total: number; latest: string | null };
  rules: { rows: RuleRow[]; week: number; latest: string | null };
};

const LIVE_JOBS = ["votes"];
const LIVE_SOURCES = ["clerk.house.gov", "senate.gov"];

async function loadPassed(): Promise<Passed[]> {
  const { rows } = await database().query(
    `with since as (select (max(vote_date)::date - 7)::text as day from roll_calls),
     rolls as (
       select r.id, r.vote_date as date, r.vote_time as time, r.number, r.chamber, r.category, r.bill_id, r.result, r.yea, r.nay,
              case when r.category = 'veto_override' then 'Over the President’s veto' end as how
       from roll_calls r where r.category in ('passage', 'veto_override') and r.bill_id is not null and r.vote_date >= (select day from since)
     ),
     voices as (
       select distinct on (a.bill_id, a.action_date, a.text ilike '%to in House%')
              a.bill_id || a.action_date || (a.text ilike '%to in House%') as id, a.action_date as date, null as time, 0::bigint as number,
              case when a.text ilike '%to in House%' then 'house' else 'senate' end as chamber, 'passage' as category, a.bill_id, 'Passed' as result,
              null::bigint as yea, null::bigint as nay,
              case when a.text ilike '%unanimous consent%' then 'Unanimous consent' when a.text ilike '%voice vote%' then 'Voice vote'
                   when a.text ilike '%without objection%' then 'Without objection' end as how
       from bill_actions a
       where a.action_date >= (select day from since) and a.text ilike 'Passed/agreed to in %'
         and not exists (select 1 from roll_calls r where r.bill_id = a.bill_id and r.vote_date = a.action_date
                         and r.category = 'passage' and r.chamber = case when a.text ilike '%to in House%' then 'house' else 'senate' end)
       order by a.bill_id, a.action_date, a.text ilike '%to in House%', a.seq
     ),
     laws as (
       select b.id || 'law' as id, b.became_law_date as date, null as time, 0::bigint as number, 'law' as chamber, 'law' as category, b.id as bill_id,
              'Passed' as result, null::bigint as yea, null::bigint as nay, null as how
       from bills b where b.became_law_date >= (select day from since)
     )
     select d.*, coalesce(nullif(b.short_title, ''), b.title) as title, b.title as official, b.id is not null as known
     from (select * from rolls union all select * from voices union all select * from laws) d left join bills b on b.id = d.bill_id
     order by d.date desc, d.category = 'law' desc, d.time desc nulls last, d.number desc, d.bill_id`,
  );
  return rows
    .filter((r) => didPass(r.result))
    .map((r) => ({
      id: r.id,
      date: r.date,
      chamber: r.chamber,
      billId: r.bill_id,
      inDatabase: r.known,
      law: r.category === "law",
      title: r.title ?? r.bill_id,
      officialTitle: r.official ?? "",
      yea: r.yea,
      nay: r.nay,
      how: r.how,
    }));
}

export async function loadMeetings(where: string, args: unknown[], order: "asc" | "desc", limit: number): Promise<Meeting[]> {
  const { rows } = await database().query(
    `select m.event_id as id, m.meeting_date as date, m.congress, m.chamber, m.title, m.meeting_type ilike 'closed%' as closed,
            coalesce((select json_agg(json_build_object('id', c.id, 'name', coalesce(p.name || ': ' || c.name, c.name)) order by c.id)
                      from committee_meeting_committees mc join committees c on c.id = mc.committee_id
                      left join committees p on p.id = c.parent_id where mc.event_id = m.event_id), '[]') as committees,
            coalesce((select json_agg(json_build_object('id', b.id, 'title', coalesce(nullif(b.short_title, ''), b.title)) order by b.id)
                      from committee_meeting_items i join bills b on b.id = i.ref where i.event_id = m.event_id and i.kind = 'bill'), '[]') as bills
     from committee_meetings m where m.status = 'Scheduled' and ${where}
     order by m.meeting_date ${order} limit ${limit}`,
    args,
  );
  return rows;
}

export async function loadNow(): Promise<Now> {
  const db = database();
  const [fresh, paused, passed, laws, rules] = await Promise.all([
    db.query<{ updated: string | null; jobs: number }>(
      `select min(done) as updated, count(*)::int as jobs from (
         select max(finished_at) as done from crawl_runs where job = any($1) and status = 'complete' group by job) j`,
      [LIVE_JOBS],
    ),
    db.query<{ source: string }>(
      `select source from source_state where source = any($1) and paused_until > to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') order by 1`,
      [LIVE_SOURCES],
    ),
    loadPassed(),
    db.query<{ total: number; latest: string | null }>(
      `select count(*)::int as total, max(became_law_date) as latest from bills
       where became_law_date is not null and congress = (select max(congress) from bills)`,
    ),
    loadNowRules(),
  ]);
  return {
    updated: fresh.rows[0]?.jobs === LIVE_JOBS.length ? fresh.rows[0].updated : null,
    paused: paused.rows.map((r) => r.source),
    passed,
    laws: laws.rows[0],
    rules,
  };
}
