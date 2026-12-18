import Link from "next/link";
import { SourceDate, StateBillItem } from "@/components/state-bill";
import { StateSelect } from "@/components/state-select";
import { StatTile } from "@/components/stat-tile";
import { Empty, Section } from "@/components/subpage";
import { plural } from "@/lib/format";
import { loadStateBillCounts, loadStateBillList, loadStateSessions, type Shown } from "@/lib/load-state-bills";
import { count, STATE_NAMES } from "@/lib/people";
import { signer } from "@/lib/state-bills";

const FILTERS: [Shown, string][] = [
  ["", "Latest action"],
  ["passed", "Passed a chamber"],
  ["law", "Signed or became law"],
];

export async function BillStatePicker() {
  const counts = await loadStateBillCounts();
  const states = counts.filter((s) => STATE_NAMES[s.state]).sort((a, b) => STATE_NAMES[a.state].localeCompare(STATE_NAMES[b.state]));
  if (states.length === 0) return <Empty>No state bills yet.</Empty>;
  return (
    <Section title="Pick a state" aside={plural(states.reduce((sum, s) => sum + s.bills, 0), "bill")}>
      <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
        {states.map((s) => (
          <li key={s.state}>
            <Link href={`/bills?state=${s.state}`} className="card press block px-4 py-3.5 hover:bg-raised">
              <p className="truncate text-[15px] font-semibold leading-snug">{STATE_NAMES[s.state]}</p>
              <p className="tabular mt-0.5 text-[13px] text-ink-muted">{plural(s.bills, "bill")}</p>
            </Link>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export async function StateBillList({ state, session, show }: { state: string; session: string; show: string }) {
  const [sessions, counts] = await Promise.all([loadStateSessions(state), loadStateBillCounts()]);
  const place = STATE_NAMES[state];
  const picker = <StateSelect state={state} base="/bills?" states={counts.map((c) => c.state)} />;
  if (sessions.length === 0)
    return (
      <>
        <div className="mt-6 flex justify-end">{picker}</div>
        <div className="mt-6">
          <Empty>No bills on record for {place}.</Empty>
        </div>
      </>
    );
  const current = sessions.find((s) => s.identifier === session) ?? sessions[0];
  const shown = (FILTERS.find(([value]) => value === show)?.[0] ?? "") as Shown;
  const { totals, bills } = await loadStateBillList(state, current.identifier, shown);
  const href = (identifier: string, filter: string) => {
    const query = new URLSearchParams({ state, ...(identifier !== sessions[0].identifier && { session: identifier }), ...(filter && { show: filter }) });
    return `/bills?${query}`;
  };
  return (
    <>
      <div className="mt-6 flex flex-col items-start justify-between gap-3 md:flex-row md:items-center">
        <SourceDate updated={current.updated} />
        {picker}
      </div>

      {sessions.length > 1 && (
        <div className="mt-5 flex gap-2 overflow-x-auto pb-1">
          {sessions.map((s) => (
            <Link
              key={s.identifier}
              href={href(s.identifier, "")}
              scroll={false}
              aria-current={s.identifier === current.identifier ? "true" : undefined}
              className={`press shrink-0 rounded-full px-3.5 py-1.5 text-[14px] font-medium ${s.identifier === current.identifier ? "bg-ink text-bg" : "bg-fill text-ink"}`}
            >
              {s.name}
            </Link>
          ))}
        </div>
      )}

      <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Bills and resolutions" value={count(totals.bills)} href={href(current.identifier, "")} />
        <StatTile label="Passed a chamber" value={count(totals.passed)} href={href(current.identifier, "passed")} />
        <StatTile label="Signed or became law" value={count(totals.law)} href={href(current.identifier, "law")} detail={`By the ${signer(state)} or without a signature`} />
        <StatTile label="Vetoed" value={count(totals.vetoed)} />
      </div>

      <Section title={current.name} aside={bills.length === 200 ? "Latest 200" : `${bills.length} shown`}>
        <div className="mb-3 flex flex-wrap gap-2">
          {FILTERS.map(([value, label]) => (
            <Link
              key={value}
              href={href(current.identifier, value)}
              scroll={false}
              aria-current={shown === value ? "true" : undefined}
              className={`press rounded-full px-3.5 py-1.5 text-[14px] font-medium ${shown === value ? "bg-ink text-bg" : "bg-fill text-ink"}`}
            >
              {label}
            </Link>
          ))}
        </div>
        {bills.length === 0 ? (
          <Empty>Nothing in this session matches.</Empty>
        ) : (
          <ul className="card divide-y divide-line overflow-hidden">
            {bills.map((b) => (
              <StateBillItem key={b.id} bill={b} />
            ))}
          </ul>
        )}
      </Section>
    </>
  );
}
