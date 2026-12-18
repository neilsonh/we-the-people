import { database } from "./db";
import { plural } from "./format";
import { partyCode, type Party } from "./people";

type Row = {
  personId: string;
  name: string;
  party: string | null;
  photo: string | null;
  state: string;
  chamber: string;
  led: number;
  joined: number;
  laws: number;
  score: number;
  rank: number;
  total: number;
  most: number;
};

export type StatePlace = {
  personId: string;
  name: string;
  party: Party;
  photos: string[];
  state: string;
  chamber: string;
  rank: number;
  score: number;
  value: string;
  detail: string;
};

export const STATE_BOARDS = {
  bills: {
    label: "Most bills",
    title: "Most bills as lead sponsor",
    note: "Bills they are a lead sponsor of in their legislature’s sessions of the last two years. Resolutions don’t count. States record this differently: some name one lead sponsor per bill, others name several.",
    column: "led",
    sub: "bills",
    detail: (r: Row) => `Also signed on to ${plural(r.joined, "other")}`,
  },
  laws: {
    label: "Became law",
    title: "Most bills that became law",
    note: "Bills they are a lead sponsor of that were signed or became law in their legislature’s sessions of the last two years, as the state recorded it.",
    column: "laws",
    sub: "bills",
    detail: (r: Row) => `Of ${plural(r.led, "bill")} as lead sponsor`,
  },
} as const;

export type StateBoardId = keyof typeof STATE_BOARDS;

export function stateBoardId(value: string | undefined): StateBoardId {
  return value && Object.hasOwn(STATE_BOARDS, value) ? (value as StateBoardId) : "bills";
}

export async function loadStateLeaderboard(id: StateBoardId, chamber: string, state: string, limit: number) {
  const board = STATE_BOARDS[id];
  const { rows } = await database().query<Row>(
    `with listed as (
       select i.person_id as "personId", s.name, s.party, s.photo_url as photo, s.state, s.chamber,
              coalesce(nullif(s.family_name, ''), s.name) as sort,
              c.led::int as led, c.joined::int as joined, c.laws::int as laws, c.${board.column}::float as score
       from state_scorecard c
       join state_people s on s.id = c.person_id and s.in_office = 1
       join person_ids i on i.scheme = 'openstates' and i.value = s.id
       where c.${board.column} > 0 and ($1 = '' or s.state = $1)
         and ($2 = '' or s.chamber = $2 or ($2 = 'upper' and s.chamber = 'legislature'))
     )
     select *, (rank() over (order by score desc))::int as rank, (count(*) over ())::int as total, (max(score) over ())::float as most
     from listed order by score desc, sort limit $3`,
    [state, chamber, limit],
  );
  return {
    total: rows[0]?.total ?? 0,
    most: rows[0]?.most ?? 0,
    places: rows.map(
      (r): StatePlace => ({
        personId: r.personId,
        name: r.name,
        party: partyCode("state", r.party),
        photos: r.photo ? [r.photo] : [],
        state: r.state,
        chamber: r.chamber,
        rank: r.rank,
        score: r.score,
        value: String(r.score),
        detail: board.detail(r),
      }),
    ),
  };
}
