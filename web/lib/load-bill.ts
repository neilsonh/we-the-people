import { database } from "./db";
import { FACE, face as known, type Face, type FaceRow } from "./face";
import { REPORTS } from "./load-lobbying";
import { passedWithoutCount } from "./legislation";
import { billLabel } from "./people";
import { reportWhy, statementParagraphs, textUrl, type ReportSection } from "./record-text";

type MaybeRow = Omit<FaceRow, "personId"> & { personId: string | null };

function face(row: MaybeRow): Face | null {
  return row.personId ? known(row as FaceRow) : null;
}

export type BillDetail = {
  id: string;
  congress: number;
  type: string;
  number: number;
  title: string;
  officialTitle: string;
  policy: string | null;
  introduced: string | null;
  passedHouse: string | null;
  passedSenate: string | null;
  toPresident: string | null;
  vetoed: string | null;
  becameLaw: string | null;
  lawNumber: string | null;
  url: string | null;
  sponsor: Face | null;
  summary: { text: string; label: string | null; date: string | null } | null;
  cosponsors: (Face & { original: boolean; withdrawn: boolean })[];
  votes: { id: string; date: string; chamber: string; question: string; decides: boolean; result: string | null; yea: number; nay: number; parties: { party: string; yea: number; nay: number }[] }[];
  actions: { date: string; chamber: string | null; text: string }[];
  texts: { name: string; date: string | null; url: string | null }[];
  costs: { title: string; date: string | null; url: string | null }[];
  lobbying: { filings: number; clients: number; top: { client: string; filings: number }[]; firms: { id: number; name: string; clients: number }[] };
  uncounted: { chamber: "house" | "senate"; date: string; how: string }[];
  noReport: string | null;
  twins: { id: string; type: string; number: number; passedHouse: string | null; passedSenate: string | null; toPresident: string | null; vetoed: string | null; becameLaw: string | null; lobbied: number }[];
  fullText: string | null;
  purposes: { heading: string; text: string }[];
  reports: { citation: string; url: string | null; sections: ReportSection[] }[];
  statements: { day: string; title: string; url: string | null; speakers: Face[]; paragraphs: string[] }[];
};

export async function loadBill(id: string): Promise<BillDetail | null> {
  const db = database();
  const bill = await db.query(
    `select b.*, ${FACE} from bills b
     left join members m on m.bioguide_id = b.sponsor_id
     left join person_ids i on i.scheme = 'bioguide' and i.value = m.bioguide_id
     where b.id = $1`,
    [id],
  );
  const b = bill.rows[0];
  if (!b) return null;
  const [summary, cosponsors, votes, actions, texts, costs, lobbying, clients, firms, purposes, reports, statements, speakers, passages, noReport, twins] = await Promise.all([
    db.query(
      `select text, action_desc as label, action_date as date from bill_summaries
       where bill_id = $1 order by action_date desc nulls last, version_code desc limit 1`,
      [id],
    ),
    db.query(
      `select ${FACE}, c.is_original as original, c.withdrawn_date is not null as withdrawn
       from bill_cosponsors c join members m using (bioguide_id)
       left join person_ids i on i.scheme = 'bioguide' and i.value = m.bioguide_id
       where c.bill_id = $1 order by c.withdrawn_date nulls first, c.is_original desc, c.sponsored_date, m.last_name`,
      [id],
    ),
    db.query(
      `select r.id, r.vote_date as date, r.chamber, coalesce(nullif(r.description, ''), r.question) as question, r.result,
              (r.category = 'passage' or r.question ilike 'On Agreeing to the Resolution%') as decides,
              r.yea, r.nay,
              coalesce((select json_agg(json_build_object('party', p.party, 'yea', p.yea, 'nay', p.nay) order by p.party desc)
                        from (select party, count(*) filter (where position = 'yea')::int as yea,
                                     count(*) filter (where position = 'nay')::int as nay
                              from votes where roll_call_id = r.id group by party) p), '[]') as parties
       from roll_calls r where r.bill_id = $1 order by r.vote_date desc, r.vote_time desc nulls last`,
      [id],
    ),
    db.query(
      `select distinct on (action_date, text) action_date as date, chamber, text
       from bill_actions where bill_id = $1 order by action_date desc, text, seq`,
      [id],
    ),
    db.query(
      `select version, version_name as name, version_date as date, url from bill_text_versions
       where bill_id = $1 order by version_date desc nulls last`,
      [id],
    ),
    db.query(`select title, pub_date as date, url from bill_cost_estimates where bill_id = $1 order by pub_date desc`, [id]),
    db.query(
      `with ${REPORTS} select count(distinct r.filing_uuid)::int as filings, count(distinct r.client_name)::int as clients
       from lobbying_bills l join reports r using (filing_uuid) where l.bill_id = $1`,
      [id],
    ),
    db.query(
      `with ${REPORTS} select r.client_name as client, count(distinct r.filing_uuid)::int as filings
       from lobbying_bills l join reports r using (filing_uuid)
       where l.bill_id = $1 group by 1 order by 2 desc, 1 limit 8`,
      [id],
    ),
    db.query(
      `with ${REPORTS} select r.registrant_id as id, min(r.registrant_name) as name, count(distinct r.client_name)::int as clients
       from lobbying_bills l join reports r using (filing_uuid)
       where l.bill_id = $1 and r.income is not null group by 1 order by 3 desc, 2 limit 6`,
      [id],
    ),
    db.query<{ heading: string; text: string }>(
      `select heading, text from bill_purposes
       where bill_id = $1 and version = (
         select version from bill_purposes where bill_id = $1
         order by array_position(array['enr','es','eh','eas','eah','rs','rh','pcs','rfs','rds','is','ih'], version) nulls last limit 1)
       order by seq`,
      [id],
    ),
    db.query<{ citation: string; url: string | null; text: string | null }>(
      `select r.citation, case when c.status = 'ok' then c.url end as url, c.text from bill_reports r left join committee_reports c using (citation)
       where r.bill_id = $1 order by r.citation`,
      [id],
    ),
    db.query<{ granule: string; day: string; title: string | null; url: string | null; text: string | null }>(
      `select granule_id as granule, day, title, url, text from bill_statements where bill_id = $1 order by day desc, granule_id`,
      [id],
    ),
    db.query<FaceRow & { granule: string }>(
      `select s.granule_id as granule, ${FACE} from bill_statement_speakers s join members m using (bioguide_id)
       left join person_ids i on i.scheme = 'bioguide' and i.value = m.bioguide_id where s.bill_id = $1`,
      [id],
    ),
    db.query<{ code: string; date: string; text: string }>(
      `select action_code as code, action_date as date, text from bill_actions
       where bill_id = $1 and action_code in ('8000', '17000') order by action_date desc, seq desc`,
      [id],
    ),
    db.query<{ date: string }>(
      `select action_date as date from bill_actions
       where bill_id = $1 and text ilike '%without written report%'
         and not exists (select 1 from bill_reports where bill_id = $1)
       order by action_date desc limit 1`,
      [id],
    ),
    db.query(
      `with ${REPORTS} select b.id, b.bill_type as type, b.number, b.passed_house_date as "passedHouse", b.passed_senate_date as "passedSenate",
              b.to_president_date as "toPresident", b.vetoed_date as vetoed, b.became_law_date as "becameLaw",
              (select count(distinct r.filing_uuid)::int from lobbying_bills l join reports r using (filing_uuid) where l.bill_id = b.id) as lobbied
       from bill_related x join bills b on b.id = x.related_id
       where x.bill_id = $1 and x.relationship = 'Identical bill' and left(b.bill_type, 1) <> left($1, 1)
       order by b.number`,
      [id],
    ),
  ]);
  const label = billLabel(b.bill_type, b.number);
  const generic = (title: string | null) => !title || /^STATEMENTS ON|^SUBMITTED RESOLUTIONS|^INTRODUCTION OF BILLS/i.test(title);
  const specificDays = new Set(statements.rows.filter((st) => !generic(st.title)).map((st) => st.day));
  const actionsByDate = actions.rows.sort((x, y) => (x.date < y.date ? 1 : x.date > y.date ? -1 : 0));
  return {
    id: b.id,
    congress: b.congress,
    type: b.bill_type,
    number: b.number,
    title: b.short_title || b.title,
    officialTitle: b.official_title || b.title,
    policy: b.policy_area,
    introduced: b.introduced_date,
    passedHouse: b.passed_house_date,
    passedSenate: b.passed_senate_date,
    toPresident: b.to_president_date,
    vetoed: b.vetoed_date,
    becameLaw: b.became_law_date,
    lawNumber: b.law_number,
    url: b.url,
    sponsor: face(b),
    summary: summary.rows[0] ? { text: summary.rows[0].text, label: summary.rows[0].label, date: summary.rows[0].date } : null,
    cosponsors: cosponsors.rows.flatMap((r) => {
      const f = face(r);
      return f ? [{ ...f, original: r.original === true || r.original === 1 || r.original === "1", withdrawn: r.withdrawn }] : [];
    }),
    votes: votes.rows,
    actions: actionsByDate,
    texts: texts.rows.map((t) => ({ name: t.name, date: t.date, url: textUrl(t.url) })),
    costs: costs.rows,
    lobbying: { filings: lobbying.rows[0]?.filings ?? 0, clients: lobbying.rows[0]?.clients ?? 0, top: clients.rows, firms: firms.rows },
    uncounted: passages.rows.flatMap((p) => {
      const how = passedWithoutCount(p.text);
      return how ? [{ chamber: p.code === "8000" ? ("house" as const) : ("senate" as const), date: p.date, how }] : [];
    }),
    noReport: noReport.rows[0]?.date ?? null,
    twins: twins.rows,
    fullText: textUrl((texts.rows.find((t) => t.version === "enr" && t.url) ?? texts.rows.find((t) => t.url))?.url ?? null),
    purposes: purposes.rows,
    reports: reports.rows.map((r) => ({ citation: r.citation, url: r.url, sections: r.text ? reportWhy(r.text) : [] })),
    statements: statements.rows
      .filter((st) => !(generic(st.title) && specificDays.has(st.day)))
      .map((st) => ({
        day: st.day,
        title: generic(st.title) ? "Statement in the Congressional Record" : st.title!.replace(/\s+/g, " "),
        url: st.url,
        speakers: speakers.rows.filter((sp) => sp.granule === st.granule).flatMap((sp) => face(sp) ?? []),
        paragraphs: st.text ? statementParagraphs(st.text, label) : [],
      }))
      .filter((st) => st.paragraphs.length > 0),
  };
}
