import { database } from "./db";
import { SHARED_NUMBER_LIMIT, type Show } from "./rules";

export type RuleRow = {
  id: string;
  type: string;
  subtype: string | null;
  title: string;
  published: string;
  signed: string | null;
  closes: string | null;
  effective: string | null;
  significant: boolean;
  orderNumber: string | null;
  agencies: string[];
};

const ROW = `d.document_number as id, d.type, d.subtype, coalesce(d.title, d.document_number) as title, d.publication_date as published, d.signing_date as signed,
  d.comments_close_on as closes, d.effective_on as effective, coalesce(d.significant, 0) = 1 as significant, d.executive_order_number as "orderNumber",
  coalesce((select json_agg(coalesce(a.name, a.raw_name) order by a.position) from federal_register_document_agencies a
            where a.document_number = d.document_number and coalesce(a.name, a.raw_name) is not null), '[]') as agencies`;

const VIEWS: Record<Show, { where: string; order: string }> = {
  open: { where: `d.type = 'Proposed Rule' and d.comments_close_on >= $1`, order: `d.comments_close_on, d.publication_date desc, d.document_number` },
  final: { where: `d.type = 'Rule' and d.publication_date <= $1`, order: `d.publication_date desc, d.document_number desc` },
  president: { where: `d.type = 'Presidential Document' and d.publication_date <= $1`, order: `d.publication_date desc, d.document_number desc` },
};

const BY_AGENCY = `exists (select 1 from federal_register_document_agencies a join federal_register_agencies g on g.id = a.agency_id
                           where a.document_number = d.document_number and g.slug = $2)`;

export async function loadRules(show: Show, today: string, agency: string, shown: number): Promise<{ rows: RuleRow[]; total: number }> {
  const view = VIEWS[show];
  const filtered = show !== "president" && agency;
  const { rows } = await database().query<RuleRow & { total: number }>(
    `select ${ROW}, (count(*) over ())::int as total from federal_register_documents d
     where ${view.where}${filtered ? ` and ${BY_AGENCY}` : ""} order by ${view.order} limit ${Number(shown)}`,
    filtered ? [today, agency] : [today],
  );
  return { rows, total: rows[0]?.total ?? 0 };
}

export type RuleCounts = { open: number; closingSoon: number; finalWeek: number; ordersYear: number; latest: string | null };

export async function loadRuleCounts(today: string): Promise<RuleCounts> {
  const { rows } = await database().query<RuleCounts>(
    `select count(*) filter (where type = 'Proposed Rule' and comments_close_on >= $1)::int as open,
            count(*) filter (where type = 'Proposed Rule' and comments_close_on >= $1 and comments_close_on <= ($1::date + 7)::text)::int as "closingSoon",
            count(*) filter (where type = 'Rule' and publication_date > ($1::date - 7)::text)::int as "finalWeek",
            count(*) filter (where subtype = 'Executive Order' and left(publication_date, 4) = left($1, 4))::int as "ordersYear",
            max(publication_date) as latest
     from federal_register_documents`,
    [today],
  );
  return rows[0];
}

export type AgencyOption = { slug: string; name: string };

export async function loadRuleAgencies(): Promise<AgencyOption[]> {
  const { rows } = await database().query<AgencyOption>(
    `select g.slug, g.name from federal_register_agencies g
     where g.slug is not null and exists (
       select 1 from federal_register_document_agencies a join federal_register_documents d using (document_number)
       where a.agency_id = g.id and d.type <> 'Presidential Document')
     order by g.name`,
  );
  return rows;
}

export async function loadNowRules(): Promise<{ rows: RuleRow[]; week: number; latest: string | null }> {
  const db = database();
  const [list, counts] = await Promise.all([
    db.query<RuleRow>(
      `select ${ROW} from federal_register_documents d
       where (d.type = 'Presidential Document' or d.significant = 1)
         and d.publication_date >= ((select max(publication_date) from federal_register_documents)::date - 14)::text
       order by d.publication_date desc, d.type = 'Presidential Document' desc, d.document_number desc limit 10`,
    ),
    db.query<{ week: number; latest: string | null }>(
      `select count(*) filter (where publication_date > (latest::date - 7)::text)::int as week, max(latest) as latest
       from federal_register_documents, (select max(publication_date) as latest from federal_register_documents) l`,
    ),
  ]);
  return { rows: list.rows, ...counts.rows[0] };
}

export type RuleDetail = RuleRow & {
  abstract: string | null;
  action: string | null;
  dates: string | null;
  pages: number | null;
  citation: string | null;
  dockets: string[];
  code: { title: number | null; part: string | null }[];
  topics: string[];
  url: string | null;
  pdf: string | null;
  text: string | null;
  commentUrl: string | null;
  correctionOf: string | null;
  offices: { name: string; slug: string | null }[];
  numbers: string[];
  related: RuleRow[];
  corrections: RuleRow[];
};

export async function loadRule(id: string): Promise<RuleDetail | null> {
  const db = database();
  const found = await db.query(
    `select ${ROW}, d.abstract, d.action, d.dates, d.page_length as pages, d.citation, d.docket_ids as dockets, d.cfr_references as code, d.topics,
            d.html_url as url, d.pdf_url as pdf, d.raw_text_url as text, coalesce(d.comment_url, d.regulations_dot_gov_url) as "commentUrl",
            (select o.document_number from federal_register_documents o where o.document_number = d.correction_of_number) as "correctionOf",
            coalesce((select json_agg(json_build_object('name', coalesce(a.name, a.raw_name), 'slug', g.slug) order by a.position)
                      from federal_register_document_agencies a left join federal_register_agencies g on g.id = a.agency_id
                      where a.document_number = d.document_number and coalesce(a.name, a.raw_name) is not null), '[]') as offices,
            coalesce((select json_agg(r.rin order by r.rin) from federal_register_document_rins r where r.document_number = d.document_number), '[]') as numbers
     from federal_register_documents d where d.document_number = $1`,
    [id],
  );
  if (found.rows.length === 0) return null;
  const [related, corrections] = await Promise.all([
    db.query<RuleRow>(
      `select ${ROW} from federal_register_documents d
       where d.document_number <> $1 and d.document_number in (
         select o.document_number from federal_register_document_rins mine join federal_register_document_rins o using (rin)
         where mine.document_number = $1
           and (select count(*) from federal_register_document_rins n where n.rin = mine.rin) <= ${SHARED_NUMBER_LIMIT})
       order by d.publication_date, d.document_number`,
      [id],
    ),
    db.query<RuleRow>(
      `select ${ROW} from federal_register_documents d where d.correction_of_number = $1 order by d.publication_date, d.document_number`,
      [id],
    ),
  ]);
  return { ...found.rows[0], related: related.rows, corrections: corrections.rows };
}
