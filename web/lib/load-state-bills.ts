import { database } from "./db";
import { partyCode, type Party } from "./people";
import type { StateDates } from "./state-bills";

const DATES = `b.passed_lower_date as "passedLower", b.passed_upper_date as "passedUpper", b.passed_legislature_date as "passedLegislature",
  b.signed_date as signed, b.vetoed_date as vetoed, b.became_law_date as "becameLaw"`;

const PERSON = `left join state_people s on s.id = x.person_id and s.in_office = 1
  left join person_ids i on i.scheme = 'openstates' and i.value = s.id`;

export type StateSession = { identifier: string; name: string; bills: number; updated: string | null };

export type StateBillRow = StateDates & {
  id: string;
  state: string;
  session: string;
  identifier: string;
  title: string;
  kind: string | null;
  introduced: string | null;
  latestDate: string | null;
  latest: string | null;
  sponsor: string | null;
  sponsors: number;
};

const TITLE = `upper(left(b.title, 1)) || substr(b.title, 2) as title`;

const ROW = `b.id, b.state, b.session, b.identifier, ${TITLE}, b.kind, b.first_action_date as introduced,
  b.latest_action_date as "latestDate", b.latest_action as latest, ${DATES},
  (select x.name from state_bill_sponsors x where x.bill_id = b.id and x.is_primary = 1 order by x.seq limit 1) as sponsor,
  (select count(*) from state_bill_sponsors x where x.bill_id = b.id)::int as sponsors`;

export async function loadStateBillCounts() {
  const { rows } = await database().query<{ state: string; bills: number }>(`select state, count(*)::int as bills from state_bills group by 1`);
  return rows;
}

export async function loadStateSessions(state: string): Promise<StateSession[]> {
  const { rows } = await database().query<StateSession>(
    `select n.identifier, coalesce(n.name, n.identifier) as name, count(b.id)::int as bills, left(n.loaded_updated_at, 10) as updated
     from state_sessions n join state_bills b on b.state = n.state and b.session = n.identifier
     where n.state = $1 group by n.identifier, n.name, n.loaded_updated_at, n.start_date, n.end_date
     order by max(b.latest_action_date) desc nulls last, n.start_date desc nulls last`,
    [state],
  );
  return rows;
}

const SHOWN = {
  "": "true",
  passed: "(b.passed_lower_date is not null or b.passed_upper_date is not null or b.passed_legislature_date is not null)",
  law: "coalesce(b.became_law_date, b.signed_date) is not null and (b.vetoed_date is null or b.vetoed_date <= coalesce(b.became_law_date, b.signed_date))",
} as const;

export type Shown = keyof typeof SHOWN;

export async function loadStateBillList(state: string, session: string, show: Shown) {
  const db = database();
  const [totals, list] = await Promise.all([
    db.query<{ bills: number; passed: number; law: number; vetoed: number }>(
      `select count(*)::int as bills, count(*) filter (where ${SHOWN.passed})::int as passed, count(*) filter (where ${SHOWN.law})::int as law,
              count(*) filter (where b.vetoed_date is not null and not (${SHOWN.law}))::int as vetoed
       from state_bills b where b.state = $1 and b.session = $2`,
      [state, session],
    ),
    db.query<StateBillRow>(
      `select ${ROW} from state_bills b where b.state = $1 and b.session = $2 and ${SHOWN[show]}
       order by b.latest_action_date desc nulls last, b.identifier limit 200`,
      [state, session],
    ),
  ]);
  return { totals: totals.rows[0], bills: list.rows };
}

export type StatePersonRef = { personId: string | null; name: string; party: Party | null; photos: string[]; chamber: string | null; district: string | null };

type RefRow = { personId: string | null; name: string; party: string | null; photo: string | null; chamber: string | null; district: string | null };

const REF = `i.person_id as "personId", coalesce(s.name, x.name) as name, s.party, s.photo_url as photo, s.chamber, s.district`;

function ref(row: RefRow): StatePersonRef {
  return {
    personId: row.personId,
    name: row.name,
    party: row.personId ? partyCode("state", row.party) : null,
    photos: row.photo ? [row.photo] : [],
    chamber: row.chamber,
    district: row.district,
  };
}

export type StateVote = {
  id: string;
  chamber: string | null;
  date: string | null;
  motion: string | null;
  result: string | null;
  yes: number | null;
  no: number | null;
  other: number | null;
  url: string | null;
  named: number;
};

const VOTE = `v.id, v.chamber, v.vote_date as date, v.motion, v.result, v.yes, v.no, v.other, v.url,
  (select count(*) from state_vote_people p where p.vote_no = v.vote_no)::int as named`;

export type StateBillPage = StateDates & {
  id: string;
  state: string;
  session: string;
  sessionName: string;
  updated: string | null;
  identifier: string;
  title: string;
  kind: string | null;
  chamber: string | null;
  subjects: string[];
  abstract: string | null;
  abstractNote: string | null;
  general: string | null;
  highlights: string | null;
  version: string | null;
  introduced: string | null;
  url: string | null;
  sponsors: (StatePersonRef & { primary: boolean })[];
  actions: { date: string | null; chamber: string | null; text: string }[];
  votes: StateVote[];
  files: { kind: string; note: string | null; date: string | null; url: string }[];
};

export async function loadStateBill(id: string): Promise<StateBillPage | null> {
  const db = database();
  const [about, sponsors, actions, votes, files] = await Promise.all([
    db.query(
      `select b.id, b.state, b.session, coalesce(n.name, b.session) as "sessionName", left(n.loaded_updated_at, 10) as updated, b.identifier, ${TITLE},
              b.kind, b.chamber, b.subjects, b.abstract, b.abstract_note as "abstractNote", d.general, d.highlights, d.version, b.first_action_date as introduced, b.url, ${DATES}
       from state_bills b left join state_sessions n on n.state = b.state and n.identifier = b.session
       left join state_bill_descriptions d on d.bill_id = b.id where b.id = $1`,
      [id],
    ),
    db.query<RefRow & { primary: boolean }>(
      `select ${REF}, x.is_primary = 1 as primary from state_bill_sponsors x ${PERSON} where x.bill_id = $1 order by x.is_primary desc, x.seq`,
      [id],
    ),
    db.query<{ date: string | null; chamber: string | null; text: string }>(
      `select action_date as date, chamber, text from state_bill_actions where bill_id = $1 order by action_date desc nulls last, seq desc`,
      [id],
    ),
    db.query<StateVote>(`select ${VOTE} from state_votes v where v.bill_id = $1 order by v.vote_date desc nulls last, v.id`, [id]),
    db.query<{ kind: string; note: string | null; date: string | null; url: string }>(
      `select kind, note, version_date as date, url from state_bill_versions where bill_id = $1 order by kind desc, seq`,
      [id],
    ),
  ]);
  const b = about.rows[0];
  if (!b) return null;
  return {
    ...b,
    subjects: b.subjects ? b.subjects.split("; ") : [],
    sponsors: sponsors.rows.map((row) => ({ ...ref(row), primary: row.primary })),
    actions: actions.rows,
    votes: votes.rows,
    files: files.rows,
  };
}

export type StateVotePage = StateVote & {
  state: string;
  bill: { id: string; identifier: string; title: string };
  people: (StatePersonRef & { option: string })[];
};

export async function loadStateVote(billId: string, id: string): Promise<StateVotePage | null> {
  const db = database();
  const [about, people] = await Promise.all([
    db.query(
      `select ${VOTE}, v.state, b.id as "onBill", b.identifier, ${TITLE} from state_votes v join state_bills b on b.id = v.bill_id where v.bill_id = $1 and v.id = $2`,
      [billId, id],
    ),
    db.query<RefRow & { option: string }>(
      `select ${REF}, x.option from state_votes v join state_vote_people x on x.vote_no = v.vote_no ${PERSON}
       where v.bill_id = $1 and v.id = $2 order by x.seq`,
      [billId, id],
    ),
  ]);
  const v = about.rows[0];
  if (!v) return null;
  const { onBill, identifier, title, ...vote } = v;
  return {
    ...vote,
    bill: { id: onBill, identifier, title },
    people: people.rows.map((row) => ({ ...ref(row), option: row.option })),
  };
}

export async function loadStateRecord(personId: string) {
  const { rows } = await database().query<{ bills: number; primary: number; votes: number }>(
    `with ids as (select value from person_ids where scheme = 'openstates' and person_id = $1)
     select (select count(*) from state_bill_sponsors x where x.person_id in (select value from ids))::int as bills,
            (select count(*) from state_bill_sponsors x where x.person_id in (select value from ids) and x.is_primary = 1)::int as primary,
            (select count(*) from state_vote_people x where x.person_id in (select value from ids))::int as votes`,
    [personId],
  );
  return rows[0];
}

export type SponsoredRow = StateBillRow & { primary: boolean; sessionName: string };

export async function loadStateBillsBy(personId: string): Promise<SponsoredRow[]> {
  const { rows } = await database().query<SponsoredRow>(
    `select ${ROW}, x.is_primary = 1 as primary, coalesce(n.name, b.session) as "sessionName"
     from person_ids i join state_bill_sponsors x on x.person_id = i.value join state_bills b on b.id = x.bill_id
     left join state_sessions n on n.state = b.state and n.identifier = b.session
     where i.scheme = 'openstates' and i.person_id = $1
     order by b.first_action_date desc nulls last, b.identifier limit 500`,
    [personId],
  );
  return rows;
}

export type StateVoteRow = {
  id: string;
  date: string | null;
  motion: string | null;
  result: string | null;
  option: string;
  yes: number | null;
  no: number | null;
  billId: string | null;
  identifier: string | null;
  title: string | null;
};

export async function loadStateVotesBy(personId: string): Promise<StateVoteRow[]> {
  const { rows } = await database().query<StateVoteRow>(
    `select v.id, v.vote_date as date, v.motion, v.result, x.option, v.yes, v.no, b.id as "billId", b.identifier, ${TITLE}
     from person_ids i join state_vote_people x on x.person_id = i.value join state_votes v on v.vote_no = x.vote_no
     left join state_bills b on b.id = v.bill_id
     where i.scheme = 'openstates' and i.person_id = $1
     order by v.vote_date desc nulls last, v.id limit 300`,
    [personId],
  );
  return rows;
}

const WEEK = (column: string) => `${column} between (current_date - 7)::text and current_date::text`;
const LAW_DATE = `coalesce(b.became_law_date, b.signed_date)`;

export type StateNowVote = {
  id: string;
  billId: string;
  state: string;
  identifier: string;
  title: string;
  chamber: string | null;
  date: string;
  motion: string | null;
  result: string | null;
  yes: number | null;
  no: number | null;
  other: number | null;
};

export async function loadStateNow(state: string) {
  const db = database();
  const each = state ? 12 : 2;
  const [week, votes, states, laws, decided, source] = await Promise.all([
    db.query<{ law: number; passed: number; vetoed: number; active: number; moved: number }>(
      `select count(*) filter (where ${WEEK(LAW_DATE)} and ${SHOWN.law})::int as law,
              count(*) filter (where ${WEEK("b.passed_lower_date")} or ${WEEK("b.passed_upper_date")} or ${WEEK("b.passed_legislature_date")})::int as passed,
              count(*) filter (where ${WEEK("b.vetoed_date")})::int as vetoed,
              count(distinct b.state) filter (where ${WEEK("b.latest_action_date")})::int as active,
              count(*) filter (where ${WEEK("b.latest_action_date")})::int as moved
       from state_bills b where $1 = '' or b.state = $1`,
      [state],
    ),
    db.query<{ votes: number }>(`select count(*)::int as votes from state_votes v where ${WEEK("v.vote_date")} and ($1 = '' or v.state = $1)`, [state]),
    db.query<{ state: string; bills: number; moved: number }>(
      `select b.state, count(*)::int as bills, count(*) filter (where ${WEEK("b.latest_action_date")})::int as moved
       from state_bills b group by 1`,
    ),
    db.query<StateBillRow>(
      `select ${ROW} from state_bills b
       join (select id, row_number() over (partition by state order by ${LAW_DATE} desc, identifier) as place
             from state_bills b where ${LAW_DATE} <= current_date::text and ${SHOWN.law} and ($1 = '' or b.state = $1)) newest
         on newest.id = b.id and newest.place <= $2
       order by ${LAW_DATE} desc, b.state, b.identifier limit 12`,
      [state, each],
    ),
    db.query<StateNowVote>(
      `select v.id, b.id as "billId", v.state, b.identifier, ${TITLE}, v.chamber, v.vote_date as date, v.motion, v.result, v.yes, v.no, v.other
       from (select v.*, row_number() over (partition by v.state order by v.vote_date desc, v.vote_no desc) as place
             from state_votes v where v.vote_date <= current_date::text and ($1 <> '' or v.vote_date >= (current_date - 60)::text)
               and ($1 = '' or v.state = $1) and v.yes is not null and v.no is not null and v.bill_id is not null) v
       join state_bills b on b.id = v.bill_id
       where v.place <= $2
       order by v.vote_date desc, v.vote_no desc limit 10`,
      [state, each],
    ),
    db.query<{ updated: string | null }>(`select left(max(loaded_updated_at), 10) as updated from state_sessions where $1 = '' or state = $1`, [state]),
  ]);
  return {
    week: { ...week.rows[0], votes: votes.rows[0].votes },
    states: states.rows,
    laws: laws.rows,
    votes: decided.rows,
    updated: source.rows[0]?.updated ?? null,
  };
}
