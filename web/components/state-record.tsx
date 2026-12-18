import Link from "next/link";
import { resultLabel, StateBillItem } from "@/components/state-bill";
import { StatTile } from "@/components/stat-tile";
import { Empty, Section, Subpage } from "@/components/subpage";
import { shortDate } from "@/lib/format";
import { loadStateBillsBy, loadStateVotesBy, type StateVoteRow } from "@/lib/load-state-bills";
import { count, type Person } from "@/lib/people";
import { lawDate, optionLabel, slugOf, stateOutcome, tookPart, vetoStands } from "@/lib/state-bills";

function Filters({ base, show, filters }: { base: string; show: string; filters: readonly (readonly [string, string])[] }) {
  return (
    <div className="mb-3 flex flex-wrap gap-2">
      {filters.map(([value, label]) => (
        <Link
          key={value}
          href={value ? `${base}?show=${value}` : base}
          scroll={false}
          aria-current={show === value ? "true" : undefined}
          className={`press rounded-full px-3.5 py-1.5 text-[14px] font-medium ${show === value ? "bg-ink text-bg" : "bg-fill text-ink"}`}
        >
          {label}
        </Link>
      ))}
    </div>
  );
}

const BILL_FILTERS = [
  ["", "All"],
  ["lead", "Lead sponsor"],
  ["passed", "Passed a chamber"],
  ["law", "Signed or became law"],
] as const;

export async function StateBillsBy({ person, show }: { person: Person; show: string }) {
  const all = await loadStateBillsBy(person.personId);
  const base = `/people/${person.personId}/bills`;
  const moved = all.filter((b) => stateOutcome(b.state, b.kind, b).moved);
  const law = all.filter((b) => lawDate(b) && !vetoStands(b));
  const lead = all.filter((b) => b.primary);
  const bills = show === "law" ? law : show === "passed" ? moved : show === "lead" ? lead : all;
  const sessions = [...new Set(bills.map((b) => b.sessionName))];
  return (
    <Subpage person={person} title="Bills and resolutions">
      {all.length === 0 ? (
        <div className="mt-8">
          <Empty>No sponsored bills on record.</Empty>
        </div>
      ) : (
        <>
          <Section title="Sponsored" aside={all.length === 500 ? "Latest 500" : undefined}>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatTile label="Bills and resolutions" value={count(all.length)} href={base} />
              <StatTile label="As lead sponsor" value={count(lead.length)} href={`${base}?show=lead`} />
              <StatTile label="Passed a chamber" value={count(moved.length)} href={`${base}?show=passed`} />
              <StatTile label="Signed or became law" value={count(law.length)} href={`${base}?show=law`} />
            </div>
          </Section>
          <div className="mt-10">
            <Filters base={base} show={BILL_FILTERS.some(([v]) => v === show) ? show : ""} filters={BILL_FILTERS} />
          </div>
          {bills.length === 0 && <Empty>None of their bills match this filter.</Empty>}
          {sessions.map((session) => {
            const list = bills.filter((b) => b.sessionName === session);
            return (
              <Section key={session} title={session} aside={`${list.length} shown`}>
                <ul className="card divide-y divide-line overflow-hidden">
                  {list.map((b) => (
                    <StateBillItem key={b.id} bill={b} note={b.primary ? "Lead sponsor" : "Cosponsor"} />
                  ))}
                </ul>
              </Section>
            );
          })}
        </>
      )}
    </Subpage>
  );
}

function Option({ option }: { option: string }) {
  return (
    <span
      className={`tabular inline-flex w-[84px] shrink-0 justify-center rounded-full py-1 text-[12px] font-semibold ${
        !tookPart(option) ? "border border-dashed border-ink-faint text-ink-faint" : option === "yes" ? "bg-ink text-bg" : "border border-ink text-ink"
      }`}
    >
      {optionLabel(option)}
    </span>
  );
}

const VOTE_FILTERS = [
  ["", "All"],
  ["yes", "Yes"],
  ["no", "No"],
  ["out", "Did not vote"],
] as const;

function matches(show: string, v: StateVoteRow) {
  return show === "out" ? !tookPart(v.option) : show === "yes" || show === "no" ? v.option === show : true;
}

export async function StateVotesBy({ person, show }: { person: Person; show: string }) {
  const votes = await loadStateVotesBy(person.personId);
  const base = `/people/${person.personId}/votes`;
  const shown = votes.filter((v) => matches(show, v));
  const oldest = votes.at(-1)?.date;
  return (
    <Subpage person={person} title="Votes">
      {votes.length === 0 ? (
        <div className="mt-8">
          <Empty>No recorded votes linked to this legislator.</Empty>
        </div>
      ) : (
        <>
          <Section title={`Last ${count(votes.length)} recorded votes`} aside={oldest ? `Since ${shortDate(oldest)}, ${oldest.slice(0, 4)}` : undefined}>
            <div className="grid grid-cols-3 gap-3">
              <StatTile label="Yes" value={count(votes.filter((v) => v.option === "yes").length)} href={`${base}?show=yes`} />
              <StatTile label="No" value={count(votes.filter((v) => v.option === "no").length)} href={`${base}?show=no`} />
              <StatTile label="Did not vote" value={count(votes.filter((v) => !tookPart(v.option)).length)} href={`${base}?show=out`} />
            </div>
          </Section>
          <Section title="Votes">
            <Filters base={base} show={VOTE_FILTERS.some(([v]) => v === show) ? show : ""} filters={VOTE_FILTERS} />
            {shown.length === 0 ? (
              <Empty>None in this stretch.</Empty>
            ) : (
              <ul className="card divide-y divide-line overflow-hidden">
                {shown.map((v, i) => (
                  <li key={i} className="flex items-start gap-3 px-4 py-3">
                    <Option option={v.option} />
                    <div className="min-w-0 flex-1">
                      {v.billId ? (
                        <Link href={`/bills/${slugOf(v.billId)}/votes/${slugOf(v.id)}`} className="line-clamp-2 text-[14px] font-medium leading-snug underline-offset-2 hover:underline">
                          {v.identifier}: {v.title}
                        </Link>
                      ) : (
                        <p className="line-clamp-2 text-[14px] font-medium leading-snug">{v.motion}</p>
                      )}
                      <p className="tabular mt-0.5 line-clamp-1 text-[12px] text-ink-muted">
                        {[shortDate(v.date), v.billId ? v.motion : null, resultLabel(v.result), v.yes !== null ? `${v.yes}–${v.no}` : null].filter(Boolean).join(" · ")}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </>
      )}
    </Subpage>
  );
}
