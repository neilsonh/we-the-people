import type { Metadata } from "next";
import Link from "next/link";
import { shortDate } from "@/components/latest";
import { StatTile } from "@/components/stat-tile";
import { Empty, member, Section, Subpage } from "@/components/subpage";
import { loadBills, type BillRow } from "@/lib/load-member";
import { billLabel, count, ordinal, percent } from "@/lib/people";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { person } = await member((await params).id);
  return { title: `${person.name} · Bills` };
}


const STAGES: Record<BillRow["stage"], string> = {
  law: "Became law",
  vetoed: "Vetoed",
  president: "Sent to the president",
  "passed both": "Passed both chambers",
  "passed one": "Passed one chamber",
  introduced: "Introduced",
};

function Stage({ stage }: { stage: BillRow["stage"] }) {
  const strong = stage === "law" || stage === "president" || stage === "passed both";
  return (
    <span
      className={`inline-block rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
        strong ? "bg-ink text-bg" : stage === "introduced" ? "bg-fill text-ink-muted" : "border border-ink text-ink"
      }`}
    >
      {STAGES[stage]}
    </span>
  );
}

type Search = Promise<{ show?: string }>;

const PASSED: BillRow["stage"][] = ["passed one", "passed both", "president", "law", "vetoed"];

const FILTERS = [
  ["", "All"],
  ["passed", "Passed a chamber"],
  ["law", "Became law"],
  ["bipartisan", "Bipartisan"],
] as const;

function keep(show: string) {
  if (show === "law") return (b: BillRow) => b.stage === "law";
  if (show === "passed") return (b: BillRow) => PASSED.includes(b.stage);
  if (show === "bipartisan") return (b: BillRow) => b.bipartisan;
  return () => true;
}

export default async function Bills({ params, searchParams }: { params: Params; searchParams: Search }) {
  const id = (await params).id;
  const show = (await searchParams).show ?? "";
  const { person, bioguideId } = await member(id);
  const all = await loadBills(bioguideId);
  const bills = all.filter(keep(show));
  const base = `/people/${id}/bills`;
  const current = all.length ? all[0].congress : null;
  const thisCongress = all.filter((b) => b.congress === current);
  const tally = (rows: BillRow[], ...stages: BillRow["stage"][]) => rows.filter((b) => stages.includes(b.stage)).length;
  const congresses = [...new Set(bills.map((b) => b.congress))];
  return (
    <Subpage person={person} title="Bills sponsored">
      {all.length === 0 ? (
        <div className="mt-8">
          <Empty>No sponsored bills on record.</Empty>
        </div>
      ) : (
        <>
          <Section title={`The ${ordinal(current!)} Congress`}>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatTile label="Sponsored" href={base} value={count(thisCongress.length)} />
              <StatTile label="Passed a chamber" href={`${base}?show=passed`} value={count(tally(thisCongress, ...PASSED))} />
              <StatTile label="Became law" href={`${base}?show=law`} value={count(tally(thisCongress, "law"))} />
              <StatTile
                label="Bipartisan"
                href={`${base}?show=bipartisan`}
                value={percent(thisCongress.length ? (thisCongress.filter((b) => b.bipartisan).length / thisCongress.length) * 100 : null, 0)}
                detail="Have a cosponsor from the other party"
              />
            </div>
          </Section>

          <div className="mt-10 flex flex-wrap gap-2">
            {FILTERS.map(([value, label]) => (
              <Link
                key={value}
                href={value ? `${base}?show=${value}` : base}
                scroll={false}
                className={`press rounded-full px-3.5 py-1.5 text-[14px] font-medium ${show === value ? "bg-ink text-bg" : "bg-fill text-ink"}`}
              >
                {label}
              </Link>
            ))}
          </div>

          {bills.length === 0 && (
            <div className="mt-4">
              <Empty>None of their bills match this filter.</Empty>
            </div>
          )}

          {congresses.map((congress) => (
            <Section
              key={congress}
              title={`${ordinal(congress)} Congress`}
              aside={`${bills.filter((b) => b.congress === congress).length} bills`}
            >
              <ul className="card divide-y divide-line overflow-hidden">
                {bills
                  .filter((b) => b.congress === congress)
                  .map((b) => (
                    <li key={b.id}>
                      <Link href={`/bills/${b.id}`} className="block px-4 py-3.5 transition-colors duration-150 hover:bg-raised">
                        <div className="flex items-center gap-2">
                          <span className="tabular text-[12px] font-semibold text-ink-muted">
                            {billLabel(b.type, b.number)}
                          </span>
                          <Stage stage={b.stage} />
                        </div>
                        <p className="mt-1.5 line-clamp-2 text-[15px] font-medium leading-snug">{b.title}</p>
                        <p className="tabular mt-1 text-[12px] text-ink-muted">
                          {[
                            b.introduced ? `Introduced ${shortDate(b.introduced)}, ${b.introduced.slice(0, 4)}` : null,
                            `${b.cosponsors} ${b.cosponsors === 1 ? "cosponsor" : "cosponsors"}`,
                            b.bipartisan ? "bipartisan" : null,
                            b.policy,
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </p>
                      </Link>
                    </li>
                  ))}
              </ul>
            </Section>
          ))}
        </>
      )}
    </Subpage>
  );
}
