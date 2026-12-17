import { database } from "./db";
import { FACE, FACE_ID, face, type Face, type FaceRow } from "./face";
import { didPass, shortOfTwoThirds } from "./legislation";

const DC_MONDAY = `date_trunc('week', now() at time zone 'America/New_York')::date::text`;

const HOUSE_DECIDED = `(a.text ilike 'Passed/agreed to in House%' or a.text ilike 'Failed of passage/not agreed to in House%'
  or a.text ~* '^Resolving differences -- House actions: (On motion that the House (suspend the rules and )?(agree to|concur in)|House agreed to)')`;

export type Scheduled = {
  id: string;
  billId: string | null;
  inDatabase: boolean;
  label: string;
  title: string;
  officialTitle: string;
  fullDebate: boolean;
  decided: { date: string; passed: boolean; yea: number | null; nay: number | null; neededTwoThirds: boolean } | null;
};

export type Week = { week: string; items: Scheduled[] };

export type Decision = {
  id: string;
  date: string;
  chamber: string;
  billId: string | null;
  inDatabase: boolean;
  nomination: boolean;
  title: string;
  officialTitle: string;
  passed: boolean;
  yea: number | null;
  nay: number | null;
  neededTwoThirds: boolean;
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

export type Filed = Face & {
  filed: string;
  trades: number;
  min: number | null;
  max: number | null;
  days: number | null;
  top: { name: string; kind: string }[];
};

export type Law = { id: string; date: string; title: string };
export type Break = Face & { breaks: number; votes: number };
export type Absence = { id: string; date: string; chamber: string; what: string; missed: number; usual: number; billId: string | null };

export type Now = {
  updated: string | null;
  paused: string[];
  weeks: Week[];
  senate: { next: string | null; proForma: boolean; nominations: number };
  decisions: Decision[];
  meetings: Meeting[];
  trades: { week: number; people: number; usual: number; filed: Filed[] };
  laws: { total: number; latest: Law[] };
  breaks: Break[];
  absences: Absence[];
};

const LIVE_JOBS = ["votes", "floor", "trades"];
const LIVE_SOURCES = ["clerk.house.gov", "senate.gov", "docs.house.gov", "disclosures-clerk.house.gov", "github-senate-ptr"];

async function loadWeeks(): Promise<Week[]> {
  const { rows } = await database().query(
    `select f.item_id as id, f.week, f.category, f.legis_num as label, f.bill_id as "billId", b.id is not null as "inDatabase",
            coalesce(nullif(b.short_title, ''), b.title, f.title) as title, coalesce(b.title, f.title) as "officialTitle",
            v.vote_date, v.result, v.yea, v.nay, v.requires, a.action_date, a.passed
     from floor_schedule f
     left join bills b on b.id = f.bill_id
     left join lateral (
       select vote_date, result, yea, nay, requires from roll_calls r
       where r.bill_id = f.bill_id and r.chamber = 'house' and r.vote_date >= f.week
         and (r.category in ('passage', 'veto_override') or r.question ilike 'On Agreeing to the Resolution%')
       order by vote_date desc, number desc limit 1
     ) v on true
     left join lateral (
       select a.action_date, a.text !~* 'fail' as passed from bill_actions a
       where a.bill_id = f.bill_id and a.action_date >= f.week and ${HOUSE_DECIDED}
       order by a.action_date desc, a.seq desc limit 1
     ) a on true
     where f.removed is null and f.week >= ${DC_MONDAY}
     order by f.week, f.category ilike '%suspension%', f.added`,
  );
  const weeks = new Map<string, Week>();
  const seen = new Set<string>();
  for (const r of rows) {
    const key = `${r.week} ${r.billId ?? r.id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    if (!weeks.has(r.week)) weeks.set(r.week, { week: r.week, items: [] });
    const roll = r.vote_date && (!r.action_date || r.vote_date >= r.action_date);
    weeks.get(r.week)!.items.push({
      id: r.id,
      billId: r.billId,
      inDatabase: r.inDatabase,
      label: r.label,
      title: r.title,
      officialTitle: r.officialTitle,
      fullDebate: !/suspension/i.test(r.category ?? ""),
      decided: roll
        ? { date: r.vote_date, passed: didPass(r.result), yea: r.yea, nay: r.nay, neededTwoThirds: !didPass(r.result) && shortOfTwoThirds(r.requires, r.yea, r.nay) }
        : r.action_date
          ? { date: r.action_date, passed: r.passed, yea: null, nay: null, neededTwoThirds: false }
          : null,
    });
  }
  return [...weeks.values()];
}

async function loadDecisions(): Promise<Decision[]> {
  const { rows } = await database().query(
    `with since as (select (max(vote_date)::date - 7)::text as day from roll_calls),
     rolls as (
       select r.id, r.vote_date as date, r.vote_time as time, r.number, r.chamber, r.category, r.bill_id, r.result, r.yea, r.nay, r.requires,
              coalesce(nullif(r.description, ''), r.question) as what, null as how
       from roll_calls r where r.category in ('passage', 'nomination', 'veto_override') and r.vote_date >= (select day from since)
     ),
     voices as (
       select distinct on (a.bill_id, a.action_date, a.text ilike '%to in House%')
              a.bill_id || a.action_date || (a.text ilike '%to in House%') as id, a.action_date as date, null as time, 0::bigint as number,
              case when a.text ilike '%to in House%' then 'house' else 'senate' end as chamber, 'passage' as category, a.bill_id, 'Passed' as result,
              null::bigint as yea, null::bigint as nay, null as requires, null as what,
              case when a.text ilike '%unanimous consent%' then 'Unanimous consent' when a.text ilike '%voice vote%' then 'Voice vote'
                   when a.text ilike '%without objection%' then 'Without objection' end as how
       from bill_actions a
       where a.action_date >= (select day from since) and a.text ilike 'Passed/agreed to in %'
         and not exists (select 1 from roll_calls r where r.bill_id = a.bill_id and r.vote_date = a.action_date
                         and r.category = 'passage' and r.chamber = case when a.text ilike '%to in House%' then 'house' else 'senate' end)
       order by a.bill_id, a.action_date, a.text ilike '%to in House%', a.seq
     )
     select d.*, coalesce(nullif(b.short_title, ''), b.title, d.what) as title, coalesce(b.title, d.what) as official, b.id is not null as known
     from (select * from rolls union all select * from voices) d left join bills b on b.id = d.bill_id
     order by d.date desc, d.time desc nulls last, d.number desc, d.bill_id`,
  );
  return rows.map((r) => ({
    id: r.id,
    date: r.date,
    chamber: r.chamber,
    billId: r.bill_id,
    inDatabase: r.known,
    nomination: r.category === "nomination",
    title: r.title.replace(/^Confirmation: /, ""),
    officialTitle: r.official,
    passed: didPass(r.result),
    yea: r.yea,
    nay: r.nay,
    neededTwoThirds: !didPass(r.result) && shortOfTwoThirds(r.requires, r.yea, r.nay),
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

async function loadFiled(): Promise<Now["trades"]> {
  const db = database();
  const [counts, filed] = await Promise.all([
    db.query<{ week: number; people: number; usual: number }>(
      `with weeks as (
         select date_trunc('week', filed_date::date) as w, count(*) as n from trade_reports
         where filed_date >= (current_date - 182)::text and filed_date < (current_date - 7)::text group by 1
       )
       select count(*)::int as week, count(distinct bioguide_id)::int as people,
              coalesce((select percentile_cont(0.5) within group (order by n) from weeks), 0)::int as usual
       from trade_reports where filed_date > (current_date - 7)::text`,
    ),
    db.query(
      `with filed as (
         select t.*, r.filed_date, r.days_to_report from current_trades t join trade_reports r using (filing_id, seq)
         where r.filed_date > (current_date - 21)::text and t.bioguide_id is not null
       ), grouped as (
         select f.bioguide_id, f.filed_date, count(*)::int as trades, sum(f.amount_min)::float as min,
                sum(coalesce(f.amount_max, f.amount_min))::float as max,
                (percentile_cont(0.5) within group (order by f.days_to_report))::int as days,
                (array_agg(json_build_object('name', coalesce(nullif(f.ticker, ''), split_part(f.asset, ' - ', 1)), 'kind', f.transaction_type)
                           order by coalesce(f.amount_max, f.amount_min) desc nulls last, f.seq))[1:20] as top
         from filed f group by 1, 2
       )
       select ${FACE}, g.filed_date as filed, g.trades, g.min, g.max, g.days, g.top
       from grouped g join members m using (bioguide_id) join ${FACE_ID}
       order by g.filed_date desc, g.max desc nulls last limit 8`,
    ),
  ]);
  return {
    ...counts.rows[0],
    filed: filed.rows.map((r) => ({ ...face(r), filed: r.filed, trades: r.trades, min: r.min, max: r.max, days: r.days, top: r.top })),
  };
}

export async function loadNow(): Promise<Now> {
  const db = database();
  const [fresh, paused, weeks, senate, decisions, meetings, trades, laws, breaks, absences] = await Promise.all([
    db.query<{ updated: string | null; jobs: number }>(
      `select min(done) as updated, count(*)::int as jobs from (
         select max(finished_at) as done from crawl_runs where job = any($1) and status = 'complete' group by job) j`,
      [LIVE_JOBS],
    ),
    db.query<{ source: string }>(
      `select source from source_state where source = any($1) and paused_until > to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') order by 1`,
      [LIVE_SOURCES],
    ),
    loadWeeks(),
    db.query<{ next: string | null; proForma: boolean; nominations: number }>(
      `select (select next_convene from senate_sessions order by day desc limit 1) as next,
              coalesce((select next_pro_forma from senate_sessions order by day desc limit 1), 0) = 1 as "proForma",
              (select count(*) from nominations where on_calendar = 1)::int as nominations`,
    ),
    loadDecisions(),
    loadMeetings(`m.meeting_date >= to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') and m.meeting_date < (current_date + 14)::text`, [], "asc", 12),
    loadFiled(),
    db.query<Law & { total: number }>(
      `select id, became_law_date as date, coalesce(nullif(short_title, ''), title) as title, (count(*) over ())::int as total
       from bills where became_law_date is not null and congress = (select max(congress) from bills)
       order by became_law_date desc, law_number desc limit 5`,
    ),
    db.query<FaceRow & { breaks: number; votes: number }>(
      `with tally as (
         select v.bioguide_id, count(*) filter (where v.position <> pm.majority)::int as breaks, count(*)::int as votes
         from votes v join roll_calls r on r.id = v.roll_call_id and r.vote_date >= (current_date - 30)::text
         join party_majority pm on pm.roll_call_id = v.roll_call_id and pm.party = v.party
         where v.position in ('yea', 'nay') and pm.majority in ('yea', 'nay') and v.party in ('D', 'R')
         group by 1
       )
       select ${FACE}, t.breaks, t.votes from tally t join members m using (bioguide_id) join ${FACE_ID}
       where m.in_office = 1 and t.breaks > 0 order by t.breaks desc, t.votes limit 5`,
    ),
    db.query<Absence>(
      `with usual as (
         select chamber, percentile_cont(0.5) within group (order by not_voting) as med
         from roll_calls where congress = (select max(congress) from roll_calls) group by 1
       )
       select r.id, r.vote_date as date, r.chamber, coalesce(nullif(r.description, ''), r.question) as what,
              r.not_voting as missed, round(u.med)::int as usual, b.id as "billId"
       from roll_calls r join usual u using (chamber) left join bills b on b.id = r.bill_id
       where r.vote_date >= (current_date - 14)::text and r.not_voting >= u.med * 2 and r.not_voting - u.med >= 8
       order by r.not_voting - u.med desc, r.vote_date desc limit 4`,
    ),
  ]);
  return {
    updated: fresh.rows[0]?.jobs === LIVE_JOBS.length ? fresh.rows[0].updated : null,
    paused: paused.rows.map((r) => r.source),
    weeks,
    senate: senate.rows[0],
    decisions,
    meetings,
    trades,
    laws: { total: laws.rows[0]?.total ?? 0, latest: laws.rows },
    breaks: breaks.rows.map((r) => ({ ...face(r), breaks: r.breaks, votes: r.votes })),
    absences: absences.rows,
  };
}
