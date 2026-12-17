import type { Metadata } from "next";
import { shortDate, TRADE_KINDS } from "@/components/latest";
import { StatTile } from "@/components/stat-tile";
import { Empty, member, Section, Subpage } from "@/components/subpage";
import { loadTrades, OWNERS, type TradeRow } from "@/lib/load-member";
import { compactMoney, count, percent } from "@/lib/people";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { person } = await member((await params).id);
  return { title: `${person.name} · Trades` };
}

function range(min: number | null, max: number | null) {
  if (min === null && max === null) return "—";
  if (max === null) return `${compactMoney(min)}+`;
  return `${compactMoney(min)}–${compactMoney(max)}`;
}

function month(date: string | null) {
  if (!date) return "Undated";
  return new Date(`${date.slice(0, 7)}-15T12:00:00Z`).toLocaleDateString("en-US", { month: "long", year: "numeric", timeZone: "UTC" });
}

function byMonth(rows: TradeRow[]) {
  const groups: { month: string; rows: TradeRow[] }[] = [];
  for (const row of rows) {
    const label = month(row.date);
    const last = groups.at(-1);
    if (last?.month === label) last.rows.push(row);
    else groups.push({ month: label, rows: [row] });
  }
  return groups;
}

function Score({ value }: { value: number | null }) {
  if (value === null) return null;
  const good = value > 0;
  return (
    <span className={`tabular text-[12px] font-medium ${good ? "text-ink" : "text-ink-faint"}`}>
      {good ? "+" : "−"}
      {Math.abs(value).toFixed(1)} pts
    </span>
  );
}

function Bars({ data }: { data: { year: string; trades: number }[] }) {
  const max = Math.max(1, ...data.map((d) => d.trades));
  return (
    <div className="card p-5">
      <div className="flex h-32 items-end gap-2">
        {data.map((d) => (
          <div key={d.year} className="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
            <span className="tabular text-[11px] text-ink-muted">{d.trades}</span>
            <div className="w-full max-w-10 rounded-t-[4px] bg-ink" style={{ height: `calc((100% - 20px) * ${d.trades / max})`, minHeight: 2 }} />
          </div>
        ))}
      </div>
      <div className="mt-2 flex gap-2 border-t border-ink pt-2">
        {data.map((d) => (
          <span key={d.year} className="tabular flex-1 text-center text-[11px] text-ink-muted">
            {d.year}
          </span>
        ))}
      </div>
    </div>
  );
}

export default async function Trades({ params }: { params: Params }) {
  const { person, bioguideId } = await member((await params).id);
  const { summary, rows } = await loadTrades(bioguideId);
  return (
    <Subpage person={person} title="Stock trades">
      {summary.trades === 0 ? (
        <div className="mt-8">
          <Empty>No trades reported in periodic transaction reports.</Empty>
        </div>
      ) : (
        <>
          <Section title="Overview">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatTile label="Trades" value={count(summary.trades)} detail={`${count(summary.purchases)} buys, ${count(summary.sales)} sales`} />
              <StatTile label="Total traded" value={range(summary.totalMin, summary.totalMax)} detail="Reported as ranges" />
              <StatTile
                label="Days to report"
                value={summary.avgDays !== null ? summary.avgDays.toFixed(0) : null}
                detail={summary.late ? `${count(summary.late)} filed after the 45-day limit` : "None filed late"}
              />
              <StatTile
                label="Beat the market"
                value={percent(summary.hitRate, 0)}
                detail={summary.scored ? `Of ${count(summary.scored)} scored trades, 3 months later vs the S&P 500` : "Not enough priced trades"}
              />
            </div>
          </Section>

          {summary.byYear.length > 1 && (
            <Section title="Trades by year">
              <Bars data={summary.byYear} />
            </Section>
          )}

          {summary.topTickers.length > 0 && (
            <Section title="Most traded">
              <div className="flex flex-wrap gap-2">
                {summary.topTickers.map((t) => (
                  <span key={t.ticker} className="card tabular px-3.5 py-2 text-[14px]">
                    <span className="font-semibold">{t.ticker}</span> <span className="text-ink-muted">{t.trades}</span>
                  </span>
                ))}
              </div>
            </Section>
          )}

          <Section title="Every trade" aside={rows.length < summary.trades ? `Latest ${rows.length}` : undefined}>
            <div className="space-y-6">
              {byMonth(rows).map((group) => (
                <div key={group.month}>
                  <h3 className="px-1 text-[13px] font-semibold uppercase tracking-wide text-ink-muted">{group.month}</h3>
                  <ul className="card mt-2 divide-y divide-line overflow-hidden">
                    {group.rows.map((t, i) => (
                      <li key={i} className="flex items-center gap-3 px-4 py-3">
                        <div className="tabular w-11 shrink-0 text-[13px] text-ink-muted">{shortDate(t.date).split(" ")[1] ?? ""}</div>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-[15px] font-semibold leading-tight">{t.ticker ?? t.asset.split(" - ")[0]}</p>
                          <p className="mt-0.5 truncate text-[12px] text-ink-muted">
                            {TRADE_KINDS[t.kind] ?? t.kind} · {OWNERS[t.owner] ?? t.owner}
                            {t.ticker ? ` · ${t.asset.split(" - ")[0]}` : ""}
                          </p>
                        </div>
                        <div className="shrink-0 text-right">
                          <p className="tabular text-[14px] font-medium">{range(t.min, t.max)}</p>
                          <Score value={t.score91} />
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
            <p className="mt-3 text-[13px] text-ink-faint">
              Points show how the stock did against the S&P 500 in the three months after the trade, counted in the trade’s favour.
            </p>
          </Section>
        </>
      )}
    </Subpage>
  );
}
