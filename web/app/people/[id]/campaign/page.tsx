import type { Metadata } from "next";
import { Row } from "@/components/lobbying";
import { StatTile } from "@/components/stat-tile";
import { Empty, Section, Subpage, member } from "@/components/subpage";
import { loadCampaign, type Cycle } from "@/lib/load-campaign";
import { compactMoney, count } from "@/lib/people";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Campaign money" };

type Params = Promise<{ id: string }>;

const SHADES = ["bg-ink", "bg-ink-muted", "bg-ink-faint", "bg-line", "bg-fill"];

function longDate(date: string | null) {
  if (!date) return null;
  return new Date(`${date.slice(0, 10)}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
}

function Sources({ cycle }: { cycle: Cycle }) {
  const total = cycle.sources.reduce((sum, s) => sum + s.amount, 0) || 1;
  return (
    <div className="card p-5">
      <div className="flex h-3 overflow-hidden rounded-full bg-fill">
        {cycle.sources.map((s, i) => (
          <div key={s.label} className={SHADES[i]} style={{ width: `${(s.amount / total) * 100}%` }} />
        ))}
      </div>
      <ul className="mt-4 grid gap-x-6 gap-y-2 sm:grid-cols-2">
        {cycle.sources.map((s, i) => (
          <li key={s.label} className="flex items-center gap-2 text-[14px]">
            <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${SHADES[i]}`} />
            <span className="flex-1">{s.label}</span>
            <span className="tabular font-semibold">{compactMoney(s.amount)}</span>
            <span className="tabular w-10 text-right text-ink-muted">{Math.round((s.amount / total) * 100)}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Outside({ cycle }: { cycle: Cycle }) {
  const sides = [
    { label: "Spent supporting them", total: cycle.outside.support, rows: cycle.outside.supporters },
    { label: "Spent opposing them", total: cycle.outside.oppose, rows: cycle.outside.opponents },
  ].filter((s) => s.total > 0);
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {sides.map((side) => (
        <div key={side.label} className="card self-start overflow-hidden">
          <div className="flex items-baseline justify-between px-5 pt-4">
            <p className="text-[13px] font-semibold uppercase tracking-wide text-ink-muted">{side.label}</p>
            <p className="tabular text-[17px] font-semibold">{compactMoney(side.total)}</p>
          </div>
          <ul className="mt-1 divide-y divide-line">
            {side.rows.map((g) => (
              <Row key={g.id} title={g.name} value={compactMoney(g.amount)} />
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

export default async function Campaign({ params }: { params: Params }) {
  const { person, bioguideId } = await member((await params).id);
  const cycles = await loadCampaign(bioguideId);
  return (
    <Subpage person={person} title="Campaign money">
      {cycles.length === 0 ? (
        <div className="mt-8">
          <Empty>No campaign filings on record.</Empty>
        </div>
      ) : (
        cycles.map((c) => (
          <div key={c.cycle}>
            <Section title={`${c.cycle} election`} aside={c.through ? `Through ${longDate(c.through)}` : undefined}>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                <StatTile label="Raised" value={compactMoney(c.raised)} />
                <StatTile label="Spent" value={compactMoney(c.spent)} />
                <StatTile label="Cash on hand" value={compactMoney(c.cash)} />
                <StatTile label="Debts" value={compactMoney(c.debts)} />
              </div>
            </Section>

            {c.sources.length > 0 && (
              <Section title="Where it came from">
                <Sources cycle={c} />
              </Section>
            )}

            {c.givers.length > 0 && (
              <Section
                title="PACs and committees that gave"
                aside={`${count(c.giverCount)} gave ${compactMoney(c.giverTotal)}${c.giverCount > c.givers.length ? ` · top ${c.givers.length}` : ""}`}
              >
                <ul className="card divide-y divide-line overflow-hidden">
                  {c.givers.map((g) => (
                    <Row
                      key={g.id}
                      title={g.name}
                      detail={[g.org, `${g.gifts} ${g.gifts === 1 ? "gift" : "gifts"}`].filter(Boolean).join(" · ")}
                      value={compactMoney(g.amount)}
                    />
                  ))}
                </ul>
              </Section>
            )}

            {(c.outside.support > 0 || c.outside.oppose > 0) && (
              <Section title="Outside spending">
                <Outside cycle={c} />
              </Section>
            )}
          </div>
        ))
      )}
    </Subpage>
  );
}
