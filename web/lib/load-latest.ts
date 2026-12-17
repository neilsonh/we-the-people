import { database } from "./db";
import { federalPhotos, partyCode, type Party } from "./people";

export type Face = { personId: string; name: string; party: Party; photos: string[]; state: string; chamber: string };

const FACE = `
  i.person_id as "personId", coalesce(m.full_name, m.first_name || ' ' || m.last_name) as name, m.party,
  m.photo_url as photo, m.official_photo_url as official, m.state, m.chamber`;

type FaceRow = { personId: string; name: string; party: string | null; photo: string | null; official: string | null; state: string; chamber: string };

function face(row: FaceRow): Face {
  return {
    personId: row.personId,
    name: row.name,
    party: partyCode("federal", row.party),
    photos: federalPhotos(row.photo, row.official),
    state: row.state,
    chamber: row.chamber,
  };
}

export type Spike = { id: string; date: string; chamber: string; what: string; missed: number; usual: number; billId: string | null };
export type Breaker = Face & { breaks: number; votes: number };
export type Trade = Face & { asset: string; ticker: string | null; kind: string; tradeDate: string | null; notified: string | null; min: number | null; max: number | null };
export type Law = { id: string; date: string; title: string; sponsor: Face | null };
export type Hearing = { id: string; date: string; chamber: string; title: string; committee: string | null; closed: boolean };

export type Latest = {
  lastVoteDay: string | null;
  votesOnLastDay: number;
  spikes: Spike[];
  breakers: Breaker[];
  trades: { count: number; usual: number; top: Trade[] };
  laws: Law[];
  hearings: { count: number; next: Hearing[] };
};

export async function loadLatest(): Promise<Latest> {
  const db = database();
  const [day, spikes, breakers, tradeCount, trades, laws, hearings] = await Promise.all([
    db.query<{ day: string | null; n: number }>(
      `select vote_date as day, count(*)::int as n from roll_calls
       where vote_date = (select max(vote_date) from roll_calls) group by 1`,
    ),
    db.query<Spike>(
      `with usual as (
         select chamber, percentile_cont(0.5) within group (order by not_voting) as med
         from roll_calls where congress = (select max(congress) from roll_calls) group by 1
       )
       select r.id, r.vote_date as date, r.chamber, coalesce(nullif(r.description, ''), r.question) as what,
              r.not_voting as missed, round(u.med)::int as usual, r.bill_id as "billId"
       from roll_calls r join usual u using (chamber)
       where r.vote_date >= (current_date - 14)::text and r.not_voting >= u.med * 2 and r.not_voting - u.med >= 8
       order by r.not_voting - u.med desc, r.vote_date desc limit 4`,
    ),
    db.query<FaceRow & { breaks: number; votes: number }>(
      `with recent as (select id from roll_calls where vote_date >= (current_date - 30)::text),
       tally as (
         select v.bioguide_id,
                count(*) filter (where v.position <> pm.majority)::int as breaks,
                count(*)::int as votes
         from votes v join recent r on r.id = v.roll_call_id
         join party_majority pm on pm.roll_call_id = v.roll_call_id and pm.party = v.party
         where v.position in ('yea', 'nay') and pm.majority in ('yea', 'nay')
         group by 1
       )
       select ${FACE}, t.breaks, t.votes
       from tally t join members m using (bioguide_id)
       join person_ids i on i.scheme = 'bioguide' and i.value = m.bioguide_id
       where m.in_office = 1 and t.breaks > 0
       order by t.breaks desc, t.votes limit 5`,
    ),
    db.query<{ week: number; usual: number }>(
      `with weeks as (
         select date_trunc('week', notified_date::date) as w, count(*) as n from current_trades
         where notified_date >= (current_date - 182)::text and notified_date < (current_date - 7)::text group by 1
       )
       select (select count(*) from current_trades where notified_date >= (current_date - 7)::text)::int as week,
              coalesce((select percentile_cont(0.5) within group (order by n) from weeks), 0)::int as usual`,
    ),
    db.query<FaceRow & { asset: string; ticker: string | null; kind: string; tradeDate: string | null; notified: string | null; min: number | null; max: number | null }>(
      `select ${FACE}, t.asset, t.ticker, t.transaction_type as kind, t.trade_date as "tradeDate",
              t.notified_date as notified, t.amount_min as min, t.amount_max as max
       from current_trades t join members m using (bioguide_id)
       join person_ids i on i.scheme = 'bioguide' and i.value = m.bioguide_id
       where t.notified_date >= (current_date - 7)::text
       order by t.amount_max desc nulls last, t.notified_date desc limit 4`,
    ),
    db.query<{ id: string; date: string; title: string } & Partial<FaceRow>>(
      `select b.id, b.became_law_date as date, coalesce(nullif(b.short_title, ''), b.title) as title, ${FACE}
       from bills b left join members m on m.bioguide_id = b.sponsor_id
       left join person_ids i on i.scheme = 'bioguide' and i.value = m.bioguide_id
       where b.became_law_date is not null order by b.became_law_date desc, b.id limit 4`,
    ),
    db.query<Hearing & { total: number }>(
      `with upcoming as (
         select event_id, meeting_date, chamber, title, meeting_type from committee_meetings
         where meeting_date >= now()::text and meeting_date < (now() + interval '7 days')::text and status = 'Scheduled'
       )
       select u.event_id as id, u.meeting_date as date, u.chamber, u.title,
              (select string_agg(name, ', ') from committee_meeting_committees c where c.event_id = u.event_id) as committee,
              u.meeting_type ilike 'closed%' as closed,
              (select count(*) from upcoming)::int as total
       from upcoming u order by u.meeting_date limit 3`,
    ),
  ]);
  return {
    lastVoteDay: day.rows[0]?.day ?? null,
    votesOnLastDay: day.rows[0]?.n ?? 0,
    spikes: spikes.rows,
    breakers: breakers.rows.map((r) => ({ ...face(r), breaks: r.breaks, votes: r.votes })),
    trades: {
      count: tradeCount.rows[0]?.week ?? 0,
      usual: tradeCount.rows[0]?.usual ?? 0,
      top: trades.rows.map((r) => ({ ...face(r), asset: r.asset, ticker: r.ticker, kind: r.kind, tradeDate: r.tradeDate, notified: r.notified, min: r.min, max: r.max })),
    },
    laws: laws.rows.map((r) => ({ id: r.id, date: r.date, title: r.title, sponsor: r.personId ? face(r as FaceRow) : null })),
    hearings: { count: hearings.rows[0]?.total ?? 0, next: hearings.rows.map((h) => ({ id: h.id, date: h.date, chamber: h.chamber, title: h.title, committee: h.committee, closed: h.closed })) },
  };
}
