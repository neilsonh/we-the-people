import { LevelSync } from "@/components/level";
import Link from "next/link";
import { Pill } from "@/components/kind-tag";
import { PartyBar } from "@/components/party-bar";
import { resultLabel, StatePersonRow, Tally } from "@/components/state-bill";
import { Section } from "@/components/subpage";
import { longDate } from "@/lib/format";
import type { StateVotePage } from "@/lib/load-state-bills";
import { stateChamber, type Party } from "@/lib/people";
import { OPTION_ORDER, optionLabel, slugOf } from "@/lib/state-bills";

export function StateVoteView({ vote: v }: { vote: StateVotePage }) {
  const options = [...new Set(v.people.map((p) => p.option))].sort((a, b) => {
    const [x, y] = [OPTION_ORDER.indexOf(a), OPTION_ORDER.indexOf(b)];
    return (x < 0 ? 99 : x) - (y < 0 ? 99 : y);
  });
  const groups = options.map((option) => {
    const people = v.people.filter((p) => p.option === option).sort((a, b) => a.name.localeCompare(b.name));
    const parties = people.reduce<Partial<Record<Party, number>>>((acc, p) => (p.party ? { ...acc, [p.party]: (acc[p.party] ?? 0) + 1 } : acc), {});
    return { option, people, parties };
  });
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <LevelSync level="state" />
      <Link href={`/bills/${slugOf(v.bill.id)}`} className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink">
        <span aria-hidden className="text-[20px] leading-none">‹</span> {v.bill.identifier}
      </Link>
      <header className="mt-5">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          {v.result && <Pill tone={v.result === "pass" ? "strong" : "line"}>{resultLabel(v.result)}</Pill>}
          <span className="tabular text-[13px] text-ink-muted">
            {[v.chamber ? stateChamber(v.state, v.chamber) : null, longDate(v.date)].filter(Boolean).join(" · ")}
          </span>
        </div>
        <h1 className="mt-2 font-display text-[26px] font-bold leading-tight tracking-tight md:text-[32px]">{v.motion ?? "Vote"}</h1>
        <p className="mt-2 line-clamp-2 text-[15px] text-ink-muted">{v.bill.title}</p>
      </header>

      {v.yes !== null && (
        <div className="card mt-6 p-5">
          <Tally vote={v} />
        </div>
      )}

      {groups.map((g) => (
        <Section key={g.option} title={optionLabel(g.option)} aside={g.people.length.toLocaleString("en-US")}>
          {Object.keys(g.parties).length > 0 && (
            <div className="card mb-3 p-5">
              <PartyBar counts={g.parties} />
            </div>
          )}
          <ul className="card grid overflow-hidden md:grid-cols-2">
            {g.people.map((p, i) => (
              <li key={i} className="border-b border-line">
                <StatePersonRow person={p} state={v.state} />
              </li>
            ))}
          </ul>
        </Section>
      ))}

      {v.url && (
        <div className="mt-8 flex justify-end">
          <a href={v.url} className="press rounded-full border border-ink px-4 py-2 text-[14px] font-medium hover:bg-surface">
            View the official record ↗
          </a>
        </div>
      )}
    </main>
  );
}
