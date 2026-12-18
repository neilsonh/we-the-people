import Link from "next/link";
import { Pill } from "@/components/kind-tag";
import { resultLabel, StateBillItem, Tally } from "@/components/state-bill";
import { StatTile } from "@/components/stat-tile";
import { Empty, Section } from "@/components/subpage";
import { longDate, plural } from "@/lib/format";
import { loadStateNow, type StateNowVote } from "@/lib/load-state-bills";
import { count, stateChamber, STATE_NAMES } from "@/lib/people";
import { slugOf } from "@/lib/state-bills";

function VoteItem({ vote: v }: { vote: StateNowVote }) {
  return (
    <li>
      <Link href={`/bills/${slugOf(v.billId)}/votes/${slugOf(v.id)}`} className="block px-4 py-3.5 transition-colors duration-150 hover:bg-raised">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          {v.result && <Pill tone={v.result === "pass" ? "strong" : "line"}>{resultLabel(v.result)}</Pill>}
          <span className="tabular text-[12px] text-ink-muted">
            {[STATE_NAMES[v.state] ?? v.state, v.chamber ? stateChamber(v.state, v.chamber) : null, longDate(v.date)].filter(Boolean).join(" · ")}
          </span>
        </div>
        <p className="mt-1.5 line-clamp-2 text-[15px] font-medium leading-snug">
          <span className="tabular text-ink-muted">{v.identifier}</span> {v.title}
        </p>
        {v.motion && <p className="mt-1 line-clamp-1 text-[13px] text-ink-muted">{v.motion}</p>}
        <div className="mt-3">
          <Tally vote={v} />
        </div>
      </Link>
    </li>
  );
}

export async function StateNow() {
  const now = await loadStateNow();
  const states = now.states.filter((s) => STATE_NAMES[s.state]).sort((a, b) => STATE_NAMES[a.state].localeCompare(STATE_NAMES[b.state]));
  return (
    <>
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">Right now in the states</h1>
      <p className="tabular mt-1 text-[15px] text-ink-muted">
        From each legislature’s own records, gathered by Open States.{now.updated ? ` Last updated on ${longDate(now.updated)}.` : ""}
      </p>

      <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Legislatures at work this week" href="#states" value={count(now.week.active)} detail={`Of ${states.length}`} />
        <StatTile label="Passed a chamber this week" value={count(now.week.passed)} detail={plural(now.week.votes, "recorded vote")} />
        <StatTile label="Signed or became law this week" href="#laws" value={count(now.week.law)} />
        <StatTile label="Vetoed this week" value={count(now.week.vetoed)} />
      </div>

      <div className="grid gap-x-8 lg:grid-cols-2">
        <div id="laws" className="scroll-mt-20">
          <Section title="Newest laws" aside="Two newest from each state">
            {now.laws.length === 0 ? (
              <Empty>No state has recorded a new law yet.</Empty>
            ) : (
              <ul className="card divide-y divide-line overflow-hidden">
                {now.laws.map((b) => (
                  <StateBillItem key={b.id} bill={b} note={STATE_NAMES[b.state] ?? b.state} />
                ))}
              </ul>
            )}
          </Section>
        </div>
        <Section title="Latest votes" aside="Two latest from each state">
          {now.votes.length === 0 ? (
            <Empty>No recorded votes yet.</Empty>
          ) : (
            <ul className="card divide-y divide-line overflow-hidden">
              {now.votes.map((v) => (
                <VoteItem key={`${v.state}-${v.id}-${v.billId}`} vote={v} />
              ))}
            </ul>
          )}
        </Section>
      </div>

      <div id="states" className="scroll-mt-20">
        <Section title="Every state" aside={plural(states.reduce((sum, s) => sum + s.bills, 0), "bill")}>
          <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
            {states.map((s) => (
              <li key={s.state}>
                <Link href={`/bills?state=${s.state}`} className="card press block px-4 py-3.5 hover:bg-raised">
                  <p className="truncate text-[15px] font-semibold leading-snug">{STATE_NAMES[s.state]}</p>
                  <p className={`tabular mt-0.5 text-[13px] ${s.moved ? "font-medium text-ink" : "text-ink-muted"}`}>
                    {s.moved ? `${plural(s.moved, "bill")} moved this week` : "Nothing this week"}
                  </p>
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      </div>
    </>
  );
}
