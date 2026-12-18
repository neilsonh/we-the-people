import type { Metadata } from "next";
import Link from "next/link";
import { KindTag, Pill } from "@/components/kind-tag";
import { shortDate } from "@/lib/format";
import { isResolution, kindOf, outcome } from "@/lib/legislation";
import { StatTile } from "@/components/stat-tile";
import { StateBillsBy } from "@/components/state-record";
import { anyone, Empty, member, Section, Subpage } from "@/components/subpage";
import { loadBills, type BillRow } from "@/lib/load-member";
import { billLabel, count, ordinal, percent } from "@/lib/people";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { person } = await anyone((await params).id);
  return { title: `${person.name} · Bills` };
}

function status(b: BillRow) {
  return outcome(kindOf(b.type, b.officialTitle), b.type, b);
}

function Stage({ bill }: { bill: BillRow }) {
  const { label, final, moved } = status(bill);
  return <Pill tone={final ? "strong" : moved ? "line" : "quiet"}>{label}</Pill>;
}

type Search = Promise<{ kind?: string; show?: string }>;

const TABS = {
  bills: {
    label: "Bills",
    meaning: "These can become law. The House and Senate both have to pass them, and then they go to the president. Constitutional amendments go to the states instead.",
    empty: "None of their bills match this filter.",
    filters: [
      ["", "All"],
      ["passed", "Passed a chamber"],
      ["law", "Became law"],
    ],
  },
  resolutions: {
    label: "Resolutions",
    meaning: "These never become law. Congress uses them to run itself, take a position, or honor someone. Most need only the House or the Senate to agree.",
    empty: "None of their resolutions match this filter.",
    filters: [
      ["", "All"],
      ["passed", "Adopted"],
    ],
  },
} as const;

type Tab = keyof typeof TABS;

const moved = (b: BillRow) => status(b).moved;

export default async function Bills({ params, searchParams }: { params: Params; searchParams: Search }) {
  const id = (await params).id;
  const search = await searchParams;
  const page = await anyone(id);
  if (!page.federal) return <StateBillsBy person={page.person} show={search.show ?? ""} />;
  const { person, bioguideId } = await member(id);
  const all = await loadBills(bioguideId);
  const tab: Tab = search.kind === "resolutions" ? "resolutions" : "bills";
  const { meaning, empty, filters } = TABS[tab];
  const show = filters.find(([value]) => value === search.show)?.[0] ?? "";
  const inTab = all.filter((b) => isResolution(b.type) === (tab === "resolutions"));
  const bills = inTab.filter((b) => (show === "law" ? Boolean(b.becameLaw) : show === "passed" ? moved(b) : true));
  const href = (kind: Tab, filter = "") => {
    const query = new URLSearchParams({ ...(kind === "resolutions" && { kind }), ...(filter && { show: filter }) }).toString();
    return `/people/${id}/bills${query && `?${query}`}`;
  };
  const current = all.length ? all[0].congress : null;
  const thisCongress = all.filter((b) => b.congress === current);
  const lawBills = thisCongress.filter((b) => !isResolution(b.type));
  const resolutions = thisCongress.filter((b) => isResolution(b.type));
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
              <StatTile label="Bills" href={href("bills")} value={count(lawBills.length)} detail={`${count(lawBills.filter(moved).length)} passed a chamber`} />
              <StatTile label="Became law" href={href("bills", "law")} value={count(lawBills.filter((b) => b.becameLaw).length)} />
              <StatTile
                label="Resolutions"
                href={href("resolutions")}
                value={count(resolutions.length)}
                detail={`${count(resolutions.filter(moved).length)} adopted`}
              />
              <StatTile
                label="Bipartisan"
                value={percent(thisCongress.length ? (thisCongress.filter((b) => b.bipartisan).length / thisCongress.length) * 100 : null, 0)}
                detail="Have a cosponsor from the other party"
              />
            </div>
          </Section>

          <nav aria-label="Bills or resolutions" className="mt-10 grid max-w-md grid-cols-2 gap-1 rounded-full bg-fill p-1">
            {(Object.keys(TABS) as Tab[]).map((kind) => (
              <Link
                key={kind}
                href={href(kind)}
                scroll={false}
                aria-current={kind === tab ? "true" : undefined}
                className={`press rounded-full py-2 text-center text-[15px] font-semibold ${kind === tab ? "bg-surface text-ink shadow-sm" : "text-ink-muted hover:text-ink"}`}
              >
                {TABS[kind].label}
              </Link>
            ))}
          </nav>
          <p className="mt-4 max-w-2xl text-[14px] leading-relaxed text-ink-muted">{meaning}</p>
          <div className="mt-4 flex flex-wrap gap-2">
            {filters.map(([value, label]) => (
              <Link
                key={value}
                href={href(tab, value)}
                scroll={false}
                aria-current={show === value ? "true" : undefined}
                className={`press rounded-full px-3.5 py-1.5 text-[14px] font-medium ${show === value ? "bg-ink text-bg" : "bg-fill text-ink"}`}
              >
                {label}
              </Link>
            ))}
          </div>

          {bills.length === 0 && (
            <div className="mt-4">
              <Empty>{empty}</Empty>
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
