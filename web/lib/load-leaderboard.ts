import { database } from "./db";
import { FACE, FACE_ID, face, type Face, type FaceRow } from "./face";
import { moneyRange, plural, shortDate } from "./format";
import { compactMoney, count } from "./people";

export type Place = Face & { rank: number; score: number; value: string; detail: string };

type Row = FaceRow & { rank: number; score: number; a: number; b: number; c: number; d: string | null };

type Board = {
  group: GroupId;
  under?: string;
  label: string;
  title: string;
  note: string;
  sub: string;
  sql: string;
  where?: string;
  lowestFirst?: boolean;
  plain?: boolean;
  value: (r: Row) => string;
  detail: (r: Row) => string;
};

export const GROUPS = { bills: "Bills", votes: "Votes", money: "Money", experience: "Experience" } as const;

export type GroupId = keyof typeof GROUPS;

const ENOUGH_VOTES = 100;
const ENOUGH_BILLS = 10;
const ENOUGH_MONTHS = 3;
const VOTING_SEAT = `m.state not in ('AS', 'DC', 'GU', 'MP', 'PR', 'VI')`;
const CAN_BECOME_LAW = `('hr', 's', 'hjres', 'sjres')`;
const RESOLUTIONS = `('hres', 'sres', 'hconres', 'sconres')`;
const FIRST_YEARS = `(values ('M000133', 1975, 1976), ('M001153', 2003, 2002), ('C001055', 2003, 2002))`;
const SPONSORED = `with mine as (
    select sponsor_id as bioguide_id, count(*) as n from bills
    where congress = (select max(congress) from bills) and bill_type in ${CAN_BECOME_LAW} group by 1),
  signed as (
    select c.bioguide_id, count(*) as n from bill_cosponsors c join bills b on b.id = c.bill_id
    where b.congress = (select max(congress) from bills) and b.bill_type in ${CAN_BECOME_LAW} and c.withdrawn_date is null group by 1),
  served as (
    select bioguide_id, sum(least(end_date::date, current_date) - greatest(start_date::date, c.opened)) / 30.44 as months
    from terms, (select make_date((1789 + (max(congress) - 1) * 2)::int, 1, 3) as opened from bills) c
    where end_date::date > c.opened group by 1)
  select bioguide_id, mine.n::float as score, coalesce(signed.n, 0)::float as a, greatest(served.months, 1)::float as b, 0::float as c, null::text as d
  from mine left join signed using (bioguide_id) join served using (bioguide_id)`;
const AGE = `select bioguide_id, extract(year from age(birthday::date))::float as score, 0::float as a, 0::float as b, 0::float as c, birthday as d from members where birthday is not null`;
const AGE_NOTE = "From each member’s official date of birth.";

const longDate = (date: string) => `${shortDate(date)}, ${date.slice(0, 4)}`;

export const BOARDS = {
  bills: {
    group: "bills",
    label: "Most bills",
    title: "Most bills sponsored",
    note: "Bills they introduced as the sponsor this Congress. Signing on to someone else’s bill as a cosponsor doesn’t count toward the order.",
    sub: "bills",
    sql: SPONSORED,
    value: (r) => String(r.score),
    detail: (r) => `Cosponsored ${count(r.a)}`,
  },
  pace: {
    group: "bills",
    under: "bills" as const,
    label: "Most bills",
    title: "Most bills per month",
    note: `Bills they introduced as the sponsor this Congress, divided by the months they’ve been in office this Congress. Leaves out members with less than ${ENOUGH_MONTHS} months.`,
    sub: "bills",
    sql: `select bioguide_id, score / b as score, score as a, b, 0::float as c, null::text as d from (${SPONSORED}) s where b >= ${ENOUGH_MONTHS}`,
    value: (r) => r.score.toFixed(1),
    detail: (r) => `${plural(r.a, "bill")} in ${plural(Math.round(r.b), "month")}`,
  },
  laws: {
    group: "bills",
    label: "Became law",
    title: "Most laws sponsored",
    note: "Bills they sponsored that became law this Congress. Many bills pass inside larger ones sponsored by someone else, and those don’t count here.",
    sub: "bills?show=law",
    sql: `select sponsor_id as bioguide_id, (count(became_law_date))::float as score, (count(*) filter (where bill_type in ('hr', 's', 'hjres', 'sjres')))::float as a,
                 0::float as b, 0::float as c, null::text as d
          from bills where congress = (select max(congress) from bills) group by 1 having count(became_law_date) > 0`,
    value: (r) => String(r.score),
    detail: (r) => `Of ${plural(r.a, "bill")} sponsored`,
  },
  across: {
    group: "bills",
    label: "Across the aisle",
    title: "Most backing from the other party",
    note: `Share of their bills with cosponsors where at least one came from the other major party. Leaves out independents and members with fewer than ${ENOUGH_BILLS} cosponsored bills.`,
    sub: "bills",
    sql: `select sponsor_id as bioguide_id, (100.0 * count(*) filter (where across) / count(*))::float as score,
                 (count(*) filter (where across))::float as a, count(*)::float as b, 0::float as c, null::text as d
          from (select b.sponsor_id, bool_or(m.party in ('D', 'R') and m.party <> s.party) as across
                from bills b join members s on s.bioguide_id = b.sponsor_id
                join bill_cosponsors c on c.bill_id = b.id and c.withdrawn_date is null join members m on m.bioguide_id = c.bioguide_id
                where b.congress = (select max(congress) from bills) and b.bill_type in ${CAN_BECOME_LAW} and s.party in ('D', 'R')
                group by b.id, b.sponsor_id) x
          group by 1 having count(*) >= ${ENOUGH_BILLS}`,
    value: (r) => `${r.score.toFixed(0)}%`,
    detail: (r) => `${count(r.a)} of ${plural(r.b, "bill")}`,
  },
  resolutions: {
    group: "bills",
    label: "Resolutions",
    title: "Most resolutions sponsored",
    note: "Resolutions never become law, so they’re counted apart from bills. Some run Congress, and others take a position or honor someone. Party leaders introduce many routine ones as part of the job. Adopted means the House or Senate agreed to it.",
    sub: "bills?kind=resolutions",
    sql: `select sponsor_id as bioguide_id, count(*)::float as score,
                 (count(*) filter (where passed_house_date is not null or passed_senate_date is not null))::float as a,
                 0::float as b, 0::float as c, null::text as d
          from bills where congress = (select max(congress) from bills) and bill_type in ${RESOLUTIONS} group by 1`,
    value: (r) => String(r.score),
    detail: (r) => `${count(r.a)} adopted`,
  },
  missed: {
    group: "votes",
    label: "Missed votes",
    title: "Most missed votes",
    note: `Share of this Congress’s roll-call votes they missed. Leaves out members with fewer than ${ENOUGH_VOTES} votes and the six territory and D.C. delegates, who can’t vote on most bills. Missing votes can have good reasons, such as illness or family leave.`,
    sub: "votes",
    sql: `select bioguide_id, missed_pct::float as score, missed::float as a, roll_calls::float as b, 0::float as c, null::text as d
          from member_vote_stats where roll_calls >= ${ENOUGH_VOTES}`,
    where: VOTING_SEAT,
    value: (r) => `${r.score.toFixed(1)}%`,
    detail: (r) => `${count(r.a)} of ${count(r.b)} votes`,
  },
  breaks: {
    group: "votes",
    label: "Breaks with party",
    title: "Most votes against their party",
    note: `Share of this Congress’s votes where they went against most of their own party. Leaves out members with fewer than ${ENOUGH_VOTES} votes, independents, and the six territory and D.C. delegates.`,
    sub: "votes?show=broke",
    sql: `select bioguide_id, (100 - with_party_pct)::float as score, party_line_chances::float as a, 0::float as b, 0::float as c, null::text as d
          from member_vote_stats where party_line_chances >= ${ENOUGH_VOTES}`,
    where: `${VOTING_SEAT} and m.party in ('D', 'R')`,
    value: (r) => `${r.score.toFixed(1)}%`,
    detail: (r) => `Of ${count(r.a)} votes`,
  },
  worth: {
    group: "money",
    label: "Net worth",
    title: "Highest net worth",
    note: "From each member’s latest annual disclosure. Forms ask for ranges, not exact amounts, so this ranks by the low end of the range. A spouse’s assets and debts count, but children’s don’t. It can leave out things the forms don’t require, such as a home they live in.",
    sub: "net-worth",
    sql: `select distinct on (bioguide_id) bioguide_id, net_low::float as score, net_high::float as a, report_year::float as b, open_ended::float as c, null::text as d
          from member_net_worth order by bioguide_id, report_year desc, filing_date desc`,
    value: (r) => `${moneyRange(r.score, r.a)}${r.c ? "+" : ""}`,
    detail: (r) => `${r.b} report`,
  },
  raised: {
    group: "money",
    label: "Money raised",
    title: "Most campaign money raised",
    note: "What their campaign has reported raising for the latest two-year election cycle. If they have more than one campaign, this is the one that raised the most. Senators run every six years, so those not on the ballot tend to raise less.",
    sub: "campaign",
    sql: `select distinct on (bioguide_id) bioguide_id, receipts::float as score, individual_contributions::float as a, pac_contributions::float as b, cycle::float as c, coverage_end::text as d
          from member_campaign_money where cycle = (select max(cycle) from member_campaign_money) and receipts > 0
          order by bioguide_id, receipts desc`,
    value: (r) => compactMoney(r.score) ?? "",
    detail: (r) => [`${compactMoney(r.b) ?? "$0"} from PACs`, r.d ? `through ${longDate(r.d)}` : null].filter(Boolean).join(", "),
  },
  trades: {
    group: "money",
    label: "Stock trades",
    title: "Most stock trades",
    note: "Every trade reported since 2023. Includes trades by spouses and children, and by outside managers.",
    sub: "trades",
    sql: `select bioguide_id, trades::float as score, total_min::float as a, total_max::float as b, 0::float as c, last_trade as d from member_trade_stats`,
    value: (r) => count(r.score) ?? "",
    detail: (r) => [moneyRange(r.a, r.b), r.d ? `latest ${shortDate(r.d)}, ${r.d.slice(0, 4)}` : null].filter(Boolean).join(", "),
  },
  late: {
    group: "money",
    label: "Late reports",
    title: "Most trades reported late",
    note: "Trades reported more than 45 days after they were made, the legal limit, since 2023. Corrected trades count from the first report.",
    sub: "trades",
    sql: `select bioguide_id, reported_late::float as score, trades::float as a, avg_days_to_report::float as b, 0::float as c, null::text as d
          from member_trade_stats where reported_late > 0`,
    value: (r) => count(r.score) ?? "",
    detail: (r) => `Of ${count(r.a)} trades, ${Math.round(r.b)} days on average`,
  },
  served: {
    group: "experience",
    label: "Years in Congress",
    title: "Longest in Congress",
    note: "Years in the House and Senate combined, counted by calendar year. Time away between terms doesn’t count.",
    sub: "",
    sql: `select t.bioguide_id,
                 sum(substr(least(t.end_date, current_date::text), 1, 4)::int - coalesce(f.began, substr(t.start_date, 1, 4)::int))::float as score,
                 min(coalesce(f.began, substr(t.start_date, 1, 4)::int))::float as a, 0::float as b, 0::float as c, null::text as d
          from terms t left join ${FIRST_YEARS} f(bioguide_id, listed, began) on f.bioguide_id = t.bioguide_id and f.listed = substr(t.start_date, 1, 4)::int
          group by 1`,
    value: (r) => plural(r.score, "year"),
    detail: (r) => `First served in ${r.a}`,
  },
  oldest: {
    group: "experience",
    label: "Oldest",
    title: "Oldest members",
    note: AGE_NOTE,
    sub: "",
    sql: AGE,
    plain: true,
    value: (r) => String(r.score),
    detail: (r) => (r.d ? `Born ${longDate(r.d)}` : ""),
  },
  youngest: {
    group: "experience",
    label: "Youngest",
    title: "Youngest members",
    note: AGE_NOTE,
    sub: "",
    sql: AGE,
    lowestFirst: true,
    plain: true,
    value: (r) => String(r.score),
    detail: (r) => (r.d ? `Born ${longDate(r.d)}` : ""),
  },
  committees: {
    group: "experience",
    label: "Committees",
    title: "On the most committees",
    note: "Counts full committees, including ones the House and Senate run together. Subcommittees are listed beside each name but don’t affect the order.",
    sub: "",
    sql: `select cm.bioguide_id, (count(*) filter (where c.parent_id is null))::float as score,
                 (count(*) filter (where c.parent_id is not null))::float as a,
                 (count(*) filter (where cm.title ~* '^(chair|chairman|chairwoman)$'))::float as b, 0::float as c, null::text as d
          from committee_members cm join committees c on c.id = cm.committee_id group by 1`,
    value: (r) => String(r.score),
    detail: (r) => [plural(r.a, "subcommittee"), r.b ? `chairs ${r.b}` : null].filter(Boolean).join(", "),
  },
} satisfies Record<string, Board>;

export type BoardId = keyof typeof BOARDS;

export function boardId(value: string | undefined): BoardId {
  return value && Object.hasOwn(BOARDS, value) ? (value as BoardId) : "bills";
}

export async function loadLeaderboard(id: BoardId, chamber: string, state: string, limit: number): Promise<{ places: Place[]; total: number; most: number }> {
  const board: Board = BOARDS[id];
  const direction = board.lowestFirst ? "asc" : "desc";
  const tie = id === "across" ? "b.b desc," : board.plain ? `b.d ${board.lowestFirst ? "desc" : "asc"},` : "";
  const { rows } = await database().query<Row & { total: number; most: number }>(
    `with board as (${board.sql}),
     ranked as (
       select ${FACE}, (rank() over (order by b.score ${direction}))::int as rank, (max(b.score) over ())::float as most, b.score, b.a, b.b, b.c, b.d, m.last_name
       from board b join members m using (bioguide_id) join ${FACE_ID}
       where m.in_office = 1 and b.score is not null and ($1 = '' or m.chamber = $1) and ${board.where ?? "true"}
     )
     select b.*, (count(*) over ())::int as total from ranked b where $2 = '' or b.state = $2
     order by b.score ${direction}, ${tie} b.last_name limit $3`,
    [chamber, state, limit],
  );
  return {
    total: rows[0]?.total ?? 0,
    most: Math.max(rows[0]?.most ?? 0, 0),
    places: rows.map((r) => ({ ...face(r), rank: r.rank, score: r.score, value: board.value(r), detail: board.detail(r) })),
  };
}

export function boardsIn(group: GroupId) {
  return (Object.keys(BOARDS) as BoardId[]).filter((id) => BOARDS[id].group === group && !("under" in BOARDS[id]));
}
