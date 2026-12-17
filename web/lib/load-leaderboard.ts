import { database } from "./db";
import { FACE, FACE_ID, face, type Face, type FaceRow } from "./face";
import { moneyRange, plural, shortDate } from "./format";
import { count } from "./people";

export type Place = Face & { rank: number; score: number; value: string; detail: string };

type Row = FaceRow & { rank: number; score: number; a: number; b: number; c: number; d: string | null };

type Board = {
  label: string;
  title: string;
  note: string;
  sub: string;
  sql: string;
  where?: string;
  value: (r: Row) => string;
  detail: (r: Row) => string;
};

const ENOUGH_VOTES = 100;
const VOTING_SEAT = `m.state not in ('AS', 'DC', 'GU', 'MP', 'PR', 'VI')`;

export const BOARDS = {
  missed: {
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
  committees: {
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
  worth: {
    label: "Net worth",
    title: "Highest net worth",
    note: "From each member’s latest annual disclosure. Forms ask for ranges, not exact amounts, so this ranks by the low end of the range. It can leave out things the forms don’t require, such as a home they live in.",
    sub: "net-worth",
    sql: `select distinct on (bioguide_id) bioguide_id, net_low::float as score, net_high::float as a, report_year::float as b, open_ended::float as c, null::text as d
          from member_net_worth order by bioguide_id, report_year desc, filing_date desc`,
    value: (r) => `${moneyRange(r.score, r.a)}${r.c ? "+" : ""}`,
    detail: (r) => `${r.b} report`,
  },
  trades: {
    label: "Stock trades",
    title: "Most stock trades",
    note: "Every trade reported since 2023. Includes trades by spouses and children, and by outside managers.",
    sub: "trades",
    sql: `select bioguide_id, trades::float as score, total_min::float as a, total_max::float as b, 0::float as c, last_trade as d from member_trade_stats`,
    value: (r) => count(r.score) ?? "",
    detail: (r) => [moneyRange(r.a, r.b), r.d ? `latest ${shortDate(r.d)}, ${r.d.slice(0, 4)}` : null].filter(Boolean).join(", "),
  },
  late: {
    label: "Late reports",
    title: "Most trades reported late",
    note: "Trades reported more than 45 days after they were made, the legal limit, since 2023. Corrected trades count from the first report.",
    sub: "trades",
    sql: `select bioguide_id, reported_late::float as score, trades::float as a, avg_days_to_report::float as b, 0::float as c, null::text as d
          from member_trade_stats where reported_late > 0`,
    value: (r) => count(r.score) ?? "",
    detail: (r) => `Of ${count(r.a)} trades, ${Math.round(r.b)} days on average`,
  },
  laws: {
    label: "Laws",
    title: "Most laws sponsored",
    note: "Bills they sponsored that became law this Congress. Many bills pass inside larger ones sponsored by someone else, and those don’t count here.",
    sub: "bills?show=law",
    sql: `select sponsor_id as bioguide_id, (count(became_law_date))::float as score, (count(*) filter (where bill_type in ('hr', 's', 'hjres', 'sjres')))::float as a,
                 0::float as b, 0::float as c, null::text as d
          from bills where congress = (select max(congress) from bills) group by 1 having count(became_law_date) > 0`,
    value: (r) => String(r.score),
    detail: (r) => `Of ${plural(r.a, "bill")} sponsored`,
  },
} satisfies Record<string, Board>;

export type BoardId = keyof typeof BOARDS;

export function boardId(value: string | undefined): BoardId {
  return value && Object.hasOwn(BOARDS, value) ? (value as BoardId) : "missed";
}

export async function loadLeaderboard(id: BoardId, chamber: string, limit: number): Promise<{ places: Place[]; total: number }> {
  const board: Board = BOARDS[id];
  const { rows } = await database().query<Row & { total: number }>(
    `with board as (${board.sql})
     select ${FACE}, (rank() over (order by b.score desc))::int as rank, (count(*) over ())::int as total, b.score, b.a, b.b, b.c, b.d
     from board b join members m using (bioguide_id) join ${FACE_ID}
     where m.in_office = 1 and b.score is not null and ($1 = '' or m.chamber = $1) and ${board.where ?? "true"}
     order by b.score desc, m.last_name limit $2`,
    [chamber, limit],
  );
  return {
    total: rows[0]?.total ?? 0,
    places: rows.map((r) => ({ ...face(r), rank: r.rank, score: r.score, value: board.value(r), detail: board.detail(r) })),
  };
}
