import type { Metadata } from "next";
import { shortDate } from "@/lib/format";
import { StatTile } from "@/components/stat-tile";
import { Empty, member, Section, Subpage } from "@/components/subpage";
import { assetType, loadNetWorth, OWNERS, type Debt, type Holding, type WorthYear } from "@/lib/load-member";
import { compactMoney, count } from "@/lib/people";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { person } = await member((await params).id);
  return { title: `${person.name} · Net worth` };
}

function range(min: number | null, max: number | null, text?: string | null) {
  if (min === null && max === null) return text || "Undisclosed";
  if (max === null || max <= (min ?? 0)) return `${compactMoney(min)}${max === null || max < (min ?? 0) ? "+" : ""}`;
  return `${compactMoney(min)}–${compactMoney(max)}`;
}

function History({ years }: { years: WorthYear[] }) {
  const top = Math.max(...years.map((y) => y.high));
  const bottom = Math.min(0, ...years.map((y) => y.low));
  const span = top - bottom || 1;
  const at = (n: number) => `${((n - bottom) / span) * 100}%`;
  return (
    <div className="card space-y-4 p-5">
      {years.map((y) => (
        <div key={y.year} className="flex items-center gap-4">
          <span className="tabular w-10 shrink-0 text-[13px] font-medium text-ink-muted">{y.year}</span>
          <div className="relative h-2.5 flex-1 rounded-full bg-fill">
            <div className="absolute inset-y-0 rounded-full bg-ink/25" style={{ left: at(y.low), right: `calc(100% - ${at(y.high)})` }} />
            <div className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface bg-ink" style={{ left: at(y.mid) }} />
          </div>
          <span className="tabular w-28 shrink-0 text-right text-[13px]">
            {compactMoney(y.low)}–{compactMoney(y.high)}
          </span>
        </div>
      ))}
      <p className="text-[12px] text-ink-faint">Shaded bar is the possible range from the disclosure; the dot is its midpoint.</p>
    </div>
  );
}

function grouped(byType: { type: string; holdings: number; min: number; max: number }[]) {
  const totals = new Map<string, { label: string; holdings: number; min: number; max: number }>();
  for (const row of byType) {
    const label = assetType(row.type);
    if (!label) continue;
    const entry = totals.get(label) ?? { label, holdings: 0, min: 0, max: 0 };
    entry.holdings += row.holdings;
    entry.min += row.min;
    entry.max += row.max;
    totals.set(label, entry);
  }
  return [...totals.values()].sort((a, b) => b.max - a.max || b.holdings - a.holdings);
}

function Mix({ rows }: { rows: ReturnType<typeof grouped> }) {
  const total = rows.reduce((sum, r) => sum + r.max, 0) || 1;
  return (
    <ul className="card divide-y divide-line overflow-hidden">
      {rows.slice(0, 10).map((r) => (
        <li key={r.label} className="px-5 py-3">
          <div className="flex items-baseline justify-between gap-3 text-[15px]">
            <span className="font-medium">{r.label}</span>
            <span className="tabular text-[14px]">{range(r.min, r.max)}</span>
          </div>
          <div className="mt-2 flex items-center gap-3">
            <div className="h-1.5 flex-1 rounded-full bg-fill">
              <div className="h-full rounded-full bg-ink" style={{ width: `${Math.max(1, (r.max / total) * 100)}%` }} />
            </div>
            <span className="tabular w-16 shrink-0 text-right text-[12px] text-ink-faint">
              {r.holdings} {r.holdings === 1 ? "item" : "items"}
            </span>
          </div>
        </li>
      ))}
    </ul>
  );
}

function Holdings({ rows }: { rows: Holding[] }) {
  return (
    <ul className="card divide-y divide-line overflow-hidden">
      {rows.map((h, i) => (
        <li key={i} className="flex items-center gap-3 px-4 py-3">
          <div className="min-w-0 flex-1">
            <p className="line-clamp-2 text-[14px] font-medium leading-snug">{h.name}</p>
            <p className="mt-0.5 text-[12px] text-ink-muted">
              {[assetType(h.type), OWNERS[h.owner] ?? h.owner].filter(Boolean).join(" · ")}
            </p>
          </div>
          <span className="tabular shrink-0 text-right text-[14px]">{range(h.min, h.max, h.text)}</span>
        </li>
      ))}
    </ul>
  );
}

function Debts({ rows }: { rows: Debt[] }) {
  return (
    <ul className="card divide-y divide-line overflow-hidden">
      {rows.map((d, i) => (
        <li key={i} className="flex items-center gap-3 px-4 py-3">
          <div className="min-w-0 flex-1">
            <p className="truncate text-[14px] font-medium">{d.creditor}</p>
            <p className="mt-0.5 text-[12px] text-ink-muted">
              {d.type ?? "Debt"} · {OWNERS[d.owner] ?? d.owner}
            </p>
          </div>
          <span className="tabular shrink-0 text-[14px]">{range(d.min, d.max, d.text)}</span>
        </li>
      ))}
    </ul>
  );
}

function total(rows: { min: number | null; max: number | null }[]) {
  const min = rows.reduce((sum, r) => sum + (r.min ?? 0), 0);
  const max = rows.reduce((sum, r) => sum + (r.max ?? r.min ?? 0), 0);
  const openEnded = rows.some((r) => r.min !== null && r.max === null);
  return `${range(min, max)}${openEnded && max > min ? "+" : ""}`;
}

export default async function NetWorth({ params }: { params: Params }) {
  const { person, bioguideId } = await member((await params).id);
  const data = await loadNetWorth(bioguideId);
  const newest = data.years.at(-1);
  if (!newest) {
    return (
      <Subpage person={person} title="Net worth">
        <div className="mt-8">
          <Empty>No annual financial disclosure has been read for this member yet.</Empty>
        </div>
      </Subpage>
    );
  }
  const previous = data.years.at(-2);
  const change = previous ? newest.mid - previous.mid : null;
  const debtsMax = data.debts.reduce((sum, d) => sum + (d.max ?? d.min ?? 0), 0);
  const mix = grouped(data.byType);
  return (
    <Subpage person={person} title="Net worth">
      <Section title={`${newest.year} disclosure`} aside={`Filed ${shortDate(newest.filed)}`}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <StatTile label="Net worth" value={`${compactMoney(newest.low)}–${compactMoney(newest.high)}`} detail={`Midpoint ${compactMoney(newest.mid)}`} />
          <StatTile
            label={previous ? `Change since ${previous.year}` : "Change"}
            value={change === null ? null : `${change >= 0 ? "+" : "−"}${compactMoney(Math.abs(change))}`}
            detail={change === null ? "Only one year on file" : "Between midpoints"}
          />
          <StatTile label="Assets listed" value={count(data.assets.length)} detail={mix[0] ? `Largest share in ${mix[0].label.toLowerCase()}` : null} />
          <StatTile label="Debts" value={data.debts.length ? `Up to ${compactMoney(debtsMax)}` : "None"} detail={`${count(data.debts.length)} listed`} />
        </div>
      </Section>

      {data.years.length > 1 && (
        <Section title="Over time">
          <History years={data.years} />
        </Section>
      )}

      {mix.length > 0 && (
        <Section title="What it’s made of">
          <Mix rows={mix} />
        </Section>
      )}

      {data.assets.length > 0 && (
        <Section title="Largest holdings" aside={data.assets.length > 25 ? `Top 25 of ${data.assets.length}` : undefined}>
          <Holdings rows={data.assets.slice(0, 25)} />
        </Section>
      )}

      {data.debts.length > 0 && (
        <Section title="Debts">
          <Debts rows={data.debts} />
        </Section>
      )}

      {(data.childAssets.length > 0 || data.childDebts.length > 0) && (
        <Section title="Children" aside="Not counted in net worth">
          <div className="grid grid-cols-2 gap-3">
            <StatTile
              label="Children’s assets"
              value={data.childAssets.length ? total(data.childAssets) : "None"}
              detail={`${count(data.childAssets.length)} listed${data.childAssets.length > 25 ? ", top 25 below" : ""}`}
            />
            <StatTile
              label="Children’s debts"
              value={data.childDebts.length ? total(data.childDebts) : "None"}
              detail={`${count(data.childDebts.length)} listed`}
            />
          </div>
          <div className="mt-3 space-y-3">
            {data.childAssets.length > 0 && <Holdings rows={data.childAssets.slice(0, 25)} />}
            {data.childDebts.length > 0 && <Debts rows={data.childDebts} />}
          </div>
        </Section>
      )}

      {newest.url && (
        <p className="mt-6 text-[13px] text-ink-faint">
          <a href={newest.url} className="underline decoration-line underline-offset-4 hover:decoration-ink">
            Read the original filing
          </a>
        </p>
      )}
    </Subpage>
  );
}
