import type { Metadata } from "next";
import Link from "next/link";
import { KindTag, Pill } from "@/components/kind-tag";
import { plural, shortDate } from "@/lib/format";
import { canBecomeLaw, kindOf, outcome } from "@/lib/legislation";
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

function status(b: BillRow) {
  return outcome(kindOf(b.type, b.officialTitle), b.type, b);
}

function isResolution(b: BillRow) {
  return !canBecomeLaw(kindOf(b.type, b.officialTitle));
}

function Stage({ bill }: { bill: BillRow }) {
  const { label, final, moved } = status(bill);
  return <Pill tone={final ? "strong" : moved ? "line" : "quiet"}>{label}</Pill>;
}

type Search = Promise<{ show?: string }>;

const FILTERS = [
  ["", "All"],
  ["bills", "Bills"],
  ["resolutions", "Resolutions"],
  ["passed", "Passed or adopted"],
  ["law", "Became law"],
  ["bipartisan", "Bipartisan"],
] as const;

function keep(show: string) {
  if (show === "law") return (b: BillRow) => Boolean(b.becameLaw);
  if (show === "passed") return (b: BillRow) => status(b).moved;
  if (show === "resolutions") return isResolution;
  if (show === "bills") return (b: BillRow) => !isResolution(b);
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
  const lawBills = thisCongress.filter((b) => !isResolution(b));
  const resolutions = thisCongress.filter(isResolution);
  const moved = (rows: BillRow[]) => rows.filter((b) => status(b).moved).length;
  const congresses = [...new Set(bills.map((b) => b.congress))];
  return (
    <Subpage person={person} title="Bills and resolutions">
      {all.length === 0 ? (
        <div className="mt-8">
          <Empty>No sponsored bills on record.</Empty>
        </div>
      ) : (
        <>
          <Section title={`The ${ordinal(current!)} Congress`}>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatTile
                label="Sponsored"
                href={base}
                value={count(thisCongress.length)}
                detail={`${plural(lawBills.length, "bill")}, ${plural(resolutions.length, "resolution")}`}
              />
              <StatTile
                label="Passed or adopted"
                href={`${base}?show=passed`}
                value={count(moved(thisCongress))}
                detail={`${plural(moved(lawBills), "bill")}, ${plural(moved(resolutions), "resolution")}`}
              />
              <StatTile label="Became law" href={`${base}?show=law`} value={count(thisCongress.filter((b) => b.becameLaw).length)} />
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
              aside={`${bills.filter((b) => b.congress === congress).length} shown`}
            >
              <ul className="card divide-y divide-line overflow-hidden">
                {bills
                  .filter((b) => b.congress === congress)
                  .map((b) => (
                    <li key={b.id}>
                      <Link href={`/bills/${b.id}`} className="block px-4 py-3.5 transition-colors duration-150 hover:bg-raised">
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                          <span className="tabular text-[12px] font-semibold text-ink-muted">
                            {billLabel(b.type, b.number)}
                          </span>
                          <Stage bill={b} />
                          <KindTag type={b.type} title={b.officialTitle} />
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
