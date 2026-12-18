import { database } from "./db";
import { federalPhotos, partyCode, partyName, type Level, type Party, type Person } from "./people";

export type Filters = {
  level: Level;
  state: string;
  chamber: string;
  party: Party | "";
  query: string;
  limit: number;
};

export type Breakdown = { chamber: string; party: Party; people: number };

type OfficeRow = {
  personId: string;
  name: string;
  level: Level;
  chamber: string;
  state: string;
  district: string | null;
  party: string | null;
  title: string | null;
  photo: string | null;
  official: string | null;
};

export const STATE_PARTY = `case when s.party like 'Democratic%' then 'D' when s.party like 'Republican%' then 'R'
  when s.party = 'Independent' then 'I' else 'O' end`;

const OFFICES = `
  select p.person_id as "personId", p.name, 'federal' as level, m.chamber, m.state, m.district::text as district,
         m.party, null as title, m.photo_url as photo, m.official_photo_url as official, m.last_name as sort_name,
         case m.party when 'D' then 'D' when 'R' then 'R' when 'I' then 'I' else 'O' end as code
  from members m
  join person_ids i on i.scheme = 'bioguide' and i.value = m.bioguide_id
  join people p on p.person_id = i.person_id
  where m.in_office = 1 and m.chamber is not null
  union all
  select p.person_id, p.name, 'state', s.chamber, s.state, s.district, s.party, s.title, s.photo_url, null,
         coalesce(nullif(s.family_name, ''), s.name),
         ${STATE_PARTY}
  from state_people s
  join person_ids i on i.scheme = 'openstates' and i.value = s.id
  join people p on p.person_id = i.person_id
  where s.in_office = 1`;

const CHAMBER_ORDER = `case chamber when 'executive' then 0 when 'senate' then 1 when 'upper' then 2
  when 'legislature' then 3 when 'house' then 4 else 5 end,
  case title when 'Governor' then 0 when 'Mayor' then 0 when 'Lieutenant Governor' then 1
  when 'Attorney General' then 2 else 3 end`;

function toPerson(row: OfficeRow): Person {
  return {
    personId: row.personId,
    name: row.name,
    level: row.level,
    chamber: row.chamber,
    state: row.state,
    district: row.district,
    party: partyCode(row.level, row.party),
    partyName: partyName(row.level, row.party),
    title: row.title,
    photos: row.level === "federal" ? federalPhotos(row.photo, row.official) : row.photo ? [row.photo] : [],
  };
}

export async function loadRegister(filters: Filters) {
  const where = `level = $1 and ($2 = '' or state = $2) and ($3 = '' or chamber = $3)`;
  const search = `($4 = '' or code = $4) and ($5 = '' or name ilike '%' || $5 || '%')`;
  const args = [filters.level, filters.state, filters.chamber, filters.party, filters.query.trim()];
  const db = database();
  const [list, total, breakdown, states, roster] = await Promise.all([
    db.query<OfficeRow>(
      `select * from (${OFFICES}) o where ${where} and ${search}
       order by state, ${CHAMBER_ORDER},
                case when district ~ '^[0-9]+$' then lpad(district, 6, '0') else district end, sort_name
       limit $6`,
      [...args, filters.limit],
    ),
    db.query<{ n: number }>(`select count(*)::int as n from (${OFFICES}) o where ${where} and ${search}`, args),
    db.query<Breakdown>(
      `select chamber, code as party, count(*)::int as people from (${OFFICES}) o where ${where}
       group by 1, 2`,
      args.slice(0, 3),
    ),
    db.query<{ state: string }>(`select distinct state from (${OFFICES}) o where level = $1 order by 1`, [
      filters.level,
    ]),
    db.query<{ changedOn: string }>(
      `select changed_on as "changedOn" from state_rosters where $1 = 'state' and state = $2`,
      [filters.level, filters.state],
    ),
  ]);
  return {
    people: list.rows.map(toPerson),
    matching: total.rows[0]?.n ?? 0,
    breakdown: breakdown.rows,
    states: states.rows.map((row) => row.state),
    listChangedOn: roster.rows[0]?.changedOn ?? null,
  };
}

export type Stat = { value: number | null; median: number | null };

export type FederalDetail = {
  bioguideId: string;
  website: string | null;
  phone: string | null;
  office: string | null;
  firstTookOffice: string | null;
  inChamberSince: string | null;
  termsInChamber: number | null;
  termEnd: string | null;
  nextElection: number | null;
  rollCalls: number | null;
  missedPct: Stat;
  withPartyPct: Stat;
  sponsored: Stat;
  becameLaw: number | null;
  bipartisanPct: number | null;
  trades: number | null;
  lastTrade: string | null;
  tradeMin: number | null;
  tradeMax: number | null;
  netLow: number | null;
  netHigh: number | null;
  netYear: number | null;
  cycle: number | null;
  raised: number | null;
  cashOnHand: number | null;
  fromIndividuals: number | null;
  fromPacs: number | null;
  census: { population: number | null; income: number | null; age: number | null; degree: number | null; poverty: number | null; uninsured: number | null; name: string | null } | null;
};

export type StateDetail = {
  email: string | null;
  capitolPhone: string | null;
  capitolAddress: string | null;
  districtPhone: string | null;
  districtAddress: string | null;
  links: { kind: string; value: string }[];
  listChangedOn: string | null;
};

export type PersonPage = { person: Person; offices: Person[]; federal: FederalDetail | null; state: StateDetail | null };

export async function loadPerson(personId: string): Promise<PersonPage | null> {
  const db = database();
  const offices = await db.query<OfficeRow>(
    `select * from (${OFFICES}) o where "personId" = $1 order by level, ${CHAMBER_ORDER}`,
    [personId],
  );
  if (offices.rows.length === 0) return null;
  const people = offices.rows.map(toPerson);
  const federalRow = offices.rows.find((row) => row.level === "federal");
  const stateRow = offices.rows.find((row) => row.level === "state");
  const [federal, state] = await Promise.all([
    federalRow ? loadFederal(personId) : null,
    stateRow ? loadState(personId) : null,
  ]);
  return { person: people[0], offices: people, federal, state };
}

async function loadFederal(personId: string): Promise<FederalDetail | null> {
  const { rows } = await database().query(
    `with me as (select value as id from person_ids where person_id = $1 and scheme = 'bioguide' limit 1),
     peers as (
       select s.chamber,
              percentile_cont(0.5) within group (order by s.missed_pct) as missed,
              percentile_cont(0.5) within group (order by s.with_party_pct) as with_party,
              percentile_cont(0.5) within group (order by s.sponsored) as sponsored
       from member_scorecard s join members m using (bioguide_id) where m.in_office = 1 group by 1
     ),
     money as (
       select * from member_campaign_money where bioguide_id = (select id from me) order by cycle desc limit 1
     ),
     worth as (
       select * from member_net_worth where bioguide_id = (select id from me) order by report_year desc, filing_date desc limit 1
     ),
     census as (
       select name, facts from member_census where bioguide_id = (select id from me) order by year desc limit 1
     )
     select p.bioguide_id as "bioguideId", p.website, p.phone, p.office,
            p.first_took_office as "firstTookOffice", p.in_chamber_since as "inChamberSince",
            p.terms_in_chamber as "termsInChamber", p.term_end as "termEnd", p.seat_election_year as "nextElection",
            s.roll_calls as "rollCalls", s.missed_pct, peers.missed, s.with_party_pct, peers.with_party,
            s.sponsored, peers.sponsored as sponsored_median, s.became_law as "becameLaw", s.bipartisan_pct as "bipartisanPct",
            t.trades, t.last_trade as "lastTrade", t.total_min::float as "tradeMin", t.total_max::float as "tradeMax",
            worth.net_low::float as "netLow", worth.net_high::float as "netHigh", worth.report_year as "netYear",
            money.cycle, money.receipts as raised, money.cash_end as "cashOnHand",
            money.individual_contributions as "fromIndividuals", money.pac_contributions as "fromPacs",
            census.name as census_name,
            (census.facts->>'DP05_0001E')::float as population, (census.facts->>'DP03_0062E')::float as income,
            (census.facts->>'DP05_0018E')::float as age, (census.facts->>'DP02_0068PE')::float as degree,
            (census.facts->>'DP03_0128PE')::float as poverty, (census.facts->>'DP03_0099PE')::float as uninsured
     from member_profile p
     left join member_scorecard s using (bioguide_id)
     left join peers on peers.chamber = p.chamber
     left join member_trade_stats t using (bioguide_id)
     left join worth on true left join money on true left join census on true
     where p.bioguide_id = (select id from me)`,
    [personId],
  );
  const r = rows[0];
  if (!r) return null;
  return {
    bioguideId: r.bioguideId,
    website: r.website || null,
    phone: r.phone || null,
    office: r.office || null,
    firstTookOffice: r.firstTookOffice,
    inChamberSince: r.inChamberSince,
    termsInChamber: r.termsInChamber,
    termEnd: r.termEnd,
    nextElection: r.nextElection,
    rollCalls: r.rollCalls,
    missedPct: { value: r.missed_pct, median: r.missed },
    withPartyPct: { value: r.with_party_pct, median: r.with_party },
    sponsored: { value: r.sponsored, median: r.sponsored_median },
    becameLaw: r.becameLaw,
    bipartisanPct: r.bipartisanPct,
    trades: r.trades,
    lastTrade: r.lastTrade,
    tradeMin: r.tradeMin,
    tradeMax: r.tradeMax,
    netLow: r.netLow,
    netHigh: r.netHigh,
    netYear: r.netYear,
    cycle: r.cycle,
    raised: r.raised,
    cashOnHand: r.cashOnHand,
    fromIndividuals: r.fromIndividuals,
    fromPacs: r.fromPacs,
    census:
      r.population === null
        ? null
        : {
            name: r.census_name,
            population: r.population,
            income: r.income,
            age: r.age,
            degree: r.degree,
            poverty: r.poverty,
            uninsured: r.uninsured,
          },
  };
}

async function loadState(personId: string): Promise<StateDetail | null> {
  const db = database();
  const { rows } = await db.query(
    `select s.id, s.email, s.capitol_phone, s.capitol_address, s.district_phone, s.district_address,
            case when s.chamber <> 'executive' then r.changed_on end as list_changed_on
     from state_people s join person_ids i on i.scheme = 'openstates' and i.value = s.id
     left join state_rosters r on r.state = s.state
     where i.person_id = $1 and s.in_office = 1 limit 1`,
    [personId],
  );
  const r = rows[0];
  if (!r) return null;
  const links = await db.query<{ kind: string; value: string }>(
    `select kind, value from state_person_links where id = $1 order by kind, value`,
    [r.id],
  );
  return {
    email: r.email || null,
    capitolPhone: r.capitol_phone || null,
    capitolAddress: r.capitol_address || null,
    districtPhone: r.district_phone || null,
    districtAddress: r.district_address || null,
    links: links.rows,
    listChangedOn: r.list_changed_on,
  };
}

export type SeatPerson = Person & { missedPct: number | null; withPartyPct: number | null; sponsored: number | null };

export async function loadSeat(layer: "house" | "senate", state: string, district: number | null): Promise<SeatPerson[]> {
  const { rows } = await database().query<OfficeRow & { missed: number | null; withParty: number | null; sponsored: number | null }>(
    `select o.*, s.missed_pct as missed, s.with_party_pct as "withParty", s.sponsored
     from (${OFFICES}) o
     join person_ids i on i.person_id = o."personId" and i.scheme = 'bioguide'
     left join member_scorecard s on s.bioguide_id = i.value
     where o.level = 'federal' and o.chamber = $1 and o.state = $2 and ($3::int is null or coalesce(o.district, '0')::int = $3)
     order by o.sort_name`,
    [layer, state, district],
  );
  return rows.map((row) => ({ ...toPerson(row), missedPct: row.missed, withPartyPct: row.withParty, sponsored: row.sponsored }));
}

export async function loadStateSeat(chamber: "upper" | "lower", state: string, code: string): Promise<SeatPerson[]> {
  const { rows } = await database().query<OfficeRow>(
    `select o.*
     from (${OFFICES}) o
     join person_ids i on i.person_id = o."personId" and i.scheme = 'openstates'
     join state_district_people d on d.person_id = i.value
     where o.level = 'state' and d.chamber = $1 and d.state = $2 and d.code = $3
     order by o.sort_name`,
    [chamber, state, code],
  );
  return rows.map((row) => ({ ...toPerson(row), missedPct: null, withPartyPct: null, sponsored: null }));
}
