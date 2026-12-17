import { committeeName } from "./committees";
import { database } from "./db";
import { FACE, FACE_ID, face, type Face, type FaceRow } from "./face";
import type { Dates } from "./legislation";
import { loadMeetings, type Meeting } from "./load-now";

export type Seat = Face & { side: string | null; rank: number | null; title: string | null };

export type CommitteeCard = {
  id: string;
  name: string;
  chamber: string;
  members: number;
  subcommittees: number;
  next: string | null;
  chair: Seat | null;
  ranking: Seat | null;
};

type SeatRow = FaceRow & { committee: string; side: string | null; rank: number | null; title: string | null };

const CHAIR = /^(chair|chairman|chairwoman)$/i;
const RANKING = /^(ranking member|vice chair|vice chairman)$/i;

const SEATS = `select ${FACE}, cm.committee_id as committee, cm.side, cm.rank::int as rank, nullif(cm.title, '') as title
  from committee_members cm join members m using (bioguide_id) join ${FACE_ID} where m.in_office = 1`;

function seat(row: SeatRow): Seat {
  return { ...face(row), side: row.side, rank: row.rank, title: row.title };
}

const UPCOMING = `to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')`;

async function cards(where: string, args: unknown[]): Promise<CommitteeCard[]> {
  const db = database();
  const [list, leaders] = await Promise.all([
    db.query<Omit<CommitteeCard, "chair" | "ranking">>(
      `select c.id, c.name, c.chamber,
              (select count(*) from committee_members cm join members m using (bioguide_id) where cm.committee_id = c.id and m.in_office = 1)::int as members,
              (select count(*) from committees s where s.parent_id = c.id)::int as subcommittees,
              (select min(m.meeting_date) from committee_meetings m join committee_meeting_committees mc using (event_id)
               where m.status = 'Scheduled' and m.meeting_date >= ${UPCOMING}
                 and mc.committee_id in (select x.id from committees x where x.id = c.id or x.parent_id = c.id)) as next
       from committees c where ${where} order by c.name`,
      args,
    ),
    db.query<SeatRow>(`${SEATS} and (cm.title ~* '^(chair|chairman|chairwoman|ranking member)$' or (cm.title ~* '^vice' and cm.side = 'minority'))
       order by cm.title !~* '^ranking', cm.rank nulls last`),
  ]);
  return list.rows.map((c) => {
    const mine = leaders.rows.filter((l) => l.committee === c.id);
    const find = (title: RegExp) => mine.find((l) => title.test(l.title ?? ""));
    const [chair, ranking] = [find(CHAIR), find(RANKING)];
    return { ...c, chair: chair ? seat(chair) : null, ranking: ranking ? seat(ranking) : null };
  });
}

export function loadCommitteeList() {
  return cards("c.parent_id is null", []).then((list) => list.sort((a, b) => committeeName(a.name).localeCompare(committeeName(b.name))));
}

export type AgendaBill = Dates & { id: string; type: string; number: number; title: string; officialTitle: string; date: string };

export type CommitteePage = {
  id: string;
  name: string;
  chamber: string;
  url: string | null;
  parent: { id: string; name: string } | null;
  seats: Seat[];
  subcommittees: CommitteeCard[];
  upcoming: Meeting[];
  recent: Meeting[];
  bills: AgendaBill[];
  billCount: number;
};

const MINE = `m.event_id in (select mc.event_id from committee_meeting_committees mc join committees c on c.id = mc.committee_id where c.id = $1 or c.parent_id = $1)`;

export async function loadCommittee(id: string): Promise<CommitteePage | null> {
  const db = database();
  const about = await db.query(
    `select c.id, c.name, c.chamber, nullif(c.url, '') as url, p.id as parent_id, p.name as parent_name
     from committees c left join committees p on p.id = c.parent_id where c.id = $1`,
    [id],
  );
  const c = about.rows[0];
  if (!c) return null;
  const [seats, subcommittees, upcoming, recent, bills] = await Promise.all([
    db.query<SeatRow>(`${SEATS} and cm.committee_id = $1 order by cm.side, cm.rank nulls last, m.last_name`, [id]),
    cards("c.parent_id = $1", [id]),
    loadMeetings(`m.meeting_date >= ${UPCOMING} and ${MINE}`, [id], "asc", 20),
    loadMeetings(`m.meeting_date < ${UPCOMING} and ${MINE}`, [id], "desc", 8),
    db.query<AgendaBill & { total: number }>(
      `with agenda as (
         select i.ref, max(m.meeting_date) as date from committee_meeting_items i join committee_meetings m using (event_id)
         where i.kind = 'bill' and m.status = 'Scheduled' and m.meeting_date >= (current_date - 90)::text and ${MINE} group by 1
       )
       select b.id, b.bill_type as type, b.number, coalesce(nullif(b.short_title, ''), b.title) as title, b.title as "officialTitle",
              b.passed_house_date as "passedHouse", b.passed_senate_date as "passedSenate", b.to_president_date as "toPresident",
              b.vetoed_date as vetoed, b.became_law_date as "becameLaw", a.date, (count(*) over ())::int as total
       from agenda a join bills b on b.id = a.ref order by a.date desc, b.id limit 40`,
      [id],
    ),
  ]);
  return {
    id: c.id,
    name: c.name,
    chamber: c.chamber,
    url: c.url,
    parent: c.parent_id ? { id: c.parent_id, name: c.parent_name } : null,
    seats: seats.rows.map(seat),
    subcommittees,
    upcoming,
    recent,
    bills: bills.rows,
    billCount: bills.rows[0]?.total ?? 0,
  };
}
