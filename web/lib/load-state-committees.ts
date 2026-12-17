import { database } from "./db";
import { partyCode, type Party } from "./people";
import { roleOrder, slugOf, stateRole } from "./state-committees";

export type StateSeat = {
  personId: string | null;
  name: string;
  party: Party | null;
  photos: string[];
  chamber: string | null;
  district: string | null;
  role: string | null;
};

export type StateCommitteeCard = { slug: string; name: string; chamber: string; members: number; leaders: StateSeat[] };

export type StateCommitteePage = {
  slug: string;
  state: string;
  name: string;
  chamber: string;
  url: string | null;
  seats: StateSeat[];
  changedOn: string | null;
};

type SeatRow = {
  committee: string;
  personId: string | null;
  name: string;
  party: string | null;
  photo: string | null;
  chamber: string | null;
  district: string | null;
  role: string;
};

const SEATS = `
  select m.committee_id as committee, i.person_id as "personId", coalesce(s.name, m.name) as name, s.party, s.photo_url as photo,
         s.chamber, s.district, m.role
  from state_committee_members m
  join state_committees c on c.id = m.committee_id and c.active = 1
  left join state_people s on s.id = m.person_id and s.in_office = 1
  left join person_ids i on i.scheme = 'openstates' and i.value = s.id
  where (m.person_id is null or s.id is not null)`;

function seat(row: SeatRow): StateSeat {
  return {
    personId: row.personId,
    name: row.name,
    party: row.personId ? partyCode("state", row.party) : null,
    photos: row.photo ? [row.photo] : [],
    chamber: row.chamber,
    district: row.district,
    role: stateRole(row.role),
  };
}

function ranked(rows: SeatRow[]) {
  return rows.map(seat).sort((a, b) => roleOrder(a.role) - roleOrder(b.role) || a.name.localeCompare(b.name));
}

export async function loadStateCommitteeCounts() {
  const { rows } = await database().query<{ state: string; committees: number }>(
    `select state, count(*)::int as committees from state_committees where active = 1 group by 1`,
  );
  return rows;
}

export async function loadStateCommittees(state: string) {
  const db = database();
  const [list, seats, roster] = await Promise.all([
    db.query<{ id: string; name: string; chamber: string }>(`select id, name, chamber from state_committees where active = 1 and state = $1`, [state]),
    db.query<SeatRow>(`${SEATS} and c.state = $1`, [state]),
    db.query<{ changedOn: string | null }>(`select committees_changed_on as "changedOn" from state_rosters where state = $1`, [state]),
  ]);
  const held = Map.groupBy(seats.rows, (row) => row.committee);
  const cards: StateCommitteeCard[] = list.rows
    .map((c) => {
      const everyone = ranked(held.get(c.id) ?? []);
      return {
        slug: slugOf(c.id),
        name: c.name,
        chamber: c.chamber,
        members: everyone.length,
        leaders: everyone.filter((s) => roleOrder(s.role) <= 2).slice(0, 2),
      };
    })
    .sort((a, b) => a.name.localeCompare(b.name));
  return { cards, changedOn: roster.rows[0]?.changedOn ?? null };
}

export async function loadStateCommittee(id: string): Promise<StateCommitteePage | null> {
  const db = database();
  const [about, seats] = await Promise.all([
    db.query<{ state: string; name: string; chamber: string; url: string | null; changedOn: string | null }>(
      `select c.state, c.name, c.chamber, c.url, r.committees_changed_on as "changedOn"
       from state_committees c left join state_rosters r on r.state = c.state where c.id = $1 and c.active = 1`,
      [id],
    ),
    db.query<SeatRow>(`${SEATS} and c.id = $1`, [id]),
  ]);
  const c = about.rows[0];
  return c ? { ...c, slug: slugOf(id), seats: ranked(seats.rows) } : null;
}

export type StateSeatOn = { slug: string; name: string; chamber: string; role: string | null };

export async function loadStateSeats(personId: string): Promise<StateSeatOn[]> {
  const { rows } = await database().query<{ id: string; name: string; chamber: string; role: string }>(
    `select c.id, c.name, c.chamber, m.role
     from person_ids i join state_committee_members m on m.person_id = i.value join state_committees c on c.id = m.committee_id and c.active = 1
     where i.scheme = 'openstates' and i.person_id = $1`,
    [personId],
  );
  return rows
    .map((r) => ({ slug: slugOf(r.id), name: r.name, chamber: r.chamber, role: stateRole(r.role) }))
    .sort((a, b) => roleOrder(a.role) - roleOrder(b.role) || a.name.localeCompare(b.name));
}
