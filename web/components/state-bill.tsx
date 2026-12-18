import { LevelSync } from "@/components/level";
import Link from "next/link";
import { Pill } from "@/components/kind-tag";
import { PARTY_TEXT, PartyBar } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { Section } from "@/components/subpage";
import { longDate, plural, shortDate } from "@/lib/format";
import type { StateBillPage, StateBillRow, StatePersonRef, StateVote } from "@/lib/load-state-bills";
import { seatLabel, STATE_NAMES, stateChamber, type Party } from "@/lib/people";
import { isStateResolution, kindLabel, lawDate, signer, slugOf, stateOutcome, vetoStands, type StateDates } from "@/lib/state-bills";

const SUMMARY_NOTE = /summary|synopsis|digest|description|abstract/i;

export function SourceDate({ updated }: { updated: string | null }) {
  if (!updated) return null;
  return (
    <p className="text-[14px] leading-relaxed text-ink-muted">
      From the legislature’s own records, gathered by Open States. This session was last updated on{" "}
      <span className="font-medium text-ink">{longDate(updated)}</span>.
    </p>
  );
}

export function StateStage({ state, kind, dates }: { state: string; kind: string | null; dates: StateDates }) {
  const { label, final, moved } = stateOutcome(state, kind, dates);
  return <Pill tone={final ? "strong" : moved ? "line" : "quiet"}>{label}</Pill>;
}

export function StateBillItem({ bill: b, note }: { bill: StateBillRow; note?: string | null }) {
  return (
    <li>
      <Link href={`/bills/${slugOf(b.id)}`} className="block px-4 py-3.5 transition-colors duration-150 hover:bg-raised">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="tabular text-[12px] font-semibold text-ink-muted">{b.identifier}</span>
          <StateStage state={b.state} kind={b.kind} dates={b} />
          <span className="text-[12px] font-semibold">{kindLabel(b.kind)}</span>
          {note && <span className="text-[12px] text-ink-muted">{note}</span>}
        </div>
        <p className="mt-1.5 line-clamp-2 text-[15px] font-medium leading-snug">{b.title}</p>
        <p className="tabular mt-1 text-[12px] text-ink-muted">
          {[
            b.latestDate ? `Last action ${shortDate(b.latestDate)}, ${b.latestDate.slice(0, 4)}` : null,
            b.sponsor ? `${b.sponsor}${b.sponsors > 1 ? ` and ${plural(b.sponsors - 1, "other")}` : ""}` : null,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </Link>
    </li>
  );
}

function Progress({ bill }: { bill: StateBillPage }) {
  const verb = isStateResolution(bill.kind) ? "Adopted by the" : "Passed the";
  const one = bill.chamber === "legislature" || bill.passedLegislature;
  const lower: [string, string | null] = [`${verb} ${stateChamber(bill.state, "lower")}`, bill.passedLower];
  const upper: [string, string | null] = [`${verb} ${stateChamber(bill.state, "upper")}`, bill.passedUpper];
  const chambers: [string, string | null][] = one
    ? [[`${verb} ${stateChamber(bill.state, "legislature")}`, bill.passedLegislature]]
    : bill.chamber === "upper"
      ? [upper, lower]
      : [lower, upper];
  const steps: [string, string | null][] = [["Introduced", bill.introduced], ...chambers];
  if (vetoStands(bill)) steps.push(["Vetoed", bill.vetoed]);
  else if (!isStateResolution(bill.kind) || lawDate(bill))
    steps.push([bill.becameLaw ? "Became law" : `Signed by the ${signer(bill.state)}`, lawDate(bill)]);
  const last = steps.findLastIndex(([, date]) => date);
  return (
    <ol className="card grid gap-0 p-5" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0, 1fr))` }}>
      {steps.map(([label, date], i) => {
        const done = Boolean(date);
        return (
          <li key={label} className="relative flex flex-col items-center text-center">
            {i > 0 && <span className={`absolute right-1/2 top-[7px] h-[2px] w-full ${i <= last ? "bg-ink" : "bg-fill"}`} aria-hidden />}
            <span className={`relative z-10 h-4 w-4 rounded-full border-2 ${done ? "border-ink bg-ink" : "border-ink-faint bg-surface"}`} />
            <span className={`mt-2 text-[12px] font-semibold leading-tight md:text-[13px] ${done ? "text-ink" : "text-ink-faint"}`}>{label}</span>
            <span className="tabular mt-0.5 text-[11px] text-ink-muted md:text-[12px]">{longDate(date) ?? "—"}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function StatePersonRow({ person: p, state, right }: { person: StatePersonRef; state: string; right?: React.ReactNode }) {
  const body = (
    <>
      <PersonPhoto name={p.name} photos={p.photos} party={p.party ?? "O"} size={36} />
      <div className="min-w-0 flex-1">
        <p className="truncate text-[15px] font-semibold leading-tight">{p.name}</p>
        {p.party && p.chamber && (
          <p className="mt-0.5 truncate text-[12px] text-ink-muted">
            <span className={`font-medium ${PARTY_TEXT[p.party]}`}>{p.party}</span> · {stateChamber(state, p.chamber)} ·{" "}
            {seatLabel({ level: "state", chamber: p.chamber, state, district: p.district }).replace(`${STATE_NAMES[state]} `, "")}
          </p>
        )}
      </div>
      {right}
    </>
  );
  return p.personId ? (
    <Link href={`/people/${p.personId}`} className="flex items-center gap-3 px-5 py-2.5 transition-colors duration-150 hover:bg-raised">
      {body}
    </Link>
  ) : (
    <div className="flex items-center gap-3 px-5 py-2.5">{body}</div>
  );
}

export function Tally({ vote: v }: { vote: Pick<StateVote, "yes" | "no" | "other"> }) {
  if (v.yes === null || v.no === null) return null;
  const total = v.yes + v.no;
  return (
    <div>
      <div className="flex h-2.5 gap-[2px] overflow-hidden rounded-full" role="img" aria-label={`${v.yes} yes, ${v.no} no`}>
        {total === 0 ? <div className="flex-1 bg-fill" /> : null}
        {v.yes > 0 && <div className="bg-ink" style={{ flexGrow: v.yes }} />}
        {v.no > 0 && <div className="bg-ink-faint" style={{ flexGrow: v.no }} />}
      </div>
      <p className="tabular mt-2 text-[13px]">
        <span className="font-semibold">{v.yes.toLocaleString("en-US")}</span> <span className="text-ink-muted">yes</span>
        <span className="ml-4 font-semibold">{v.no.toLocaleString("en-US")}</span> <span className="text-ink-muted">no</span>
        {v.other ? (
          <>
            <span className="ml-4 font-semibold">{v.other.toLocaleString("en-US")}</span> <span className="text-ink-muted">not voting</span>
          </>
        ) : null}
      </p>
    </div>
  );
}

export function resultLabel(result: string | null) {
  return result === "pass" ? "Passed" : result === "fail" ? "Failed" : result;
}

function VoteCard({ vote: v, bill }: { vote: StateVote; bill: StateBillPage }) {
  const body = (
    <>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        {v.result && <Pill tone={v.result === "pass" ? "strong" : "line"}>{resultLabel(v.result)}</Pill>}
        <span className="tabular text-[12px] text-ink-muted">
          {[v.chamber ? stateChamber(bill.state, v.chamber) : null, longDate(v.date)].filter(Boolean).join(" · ")}
        </span>
        {v.named > 0 && <span aria-hidden className="ml-auto text-[17px] leading-none text-ink-faint">›</span>}
      </div>
      {v.motion && <p className="mt-2 line-clamp-2 text-[15px] font-medium leading-snug">{v.motion}</p>}
      <div className="mt-3">
        <Tally vote={v} />
      </div>
    </>
  );
  return (
    <li>
      {v.named > 0 ? (
        <Link href={`/bills/${slugOf(bill.id)}/votes/${slugOf(v.id)}`} className="card press block p-5 hover:bg-raised">
          {body}
        </Link>
      ) : (
        <div className="card p-5">{body}</div>
      )}
    </li>
  );
}

function Actions({ actions, state }: { actions: StateBillPage["actions"]; state: string }) {
  return (
    <ol className="space-y-3">
      {actions.map((a, i) => (
        <li key={i} className="flex gap-4 text-[14px]">
          <span className="tabular w-24 shrink-0 text-ink-muted">{longDate(a.date)}</span>
          <span className="min-w-0 leading-snug">
            {a.text}
            {a.chamber && a.chamber !== "legislature" && <span className="text-ink-faint"> · {stateChamber(state, a.chamber)}</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}

export function StateBill({ bill }: { bill: StateBillPage }) {
  const place = STATE_NAMES[bill.state] ?? bill.state;
  const primary = bill.sponsors.filter((s) => s.primary);
  const others = bill.sponsors.filter((s) => !s.primary);
  const byParty = bill.sponsors.reduce<Partial<Record<Party, number>>>((acc, s) => (s.party ? { ...acc, [s.party]: (acc[s.party] ?? 0) + 1 } : acc), {});
  const summary = bill.abstract && SUMMARY_NOTE.test(bill.abstractNote ?? "") && bill.abstract.toLowerCase() !== bill.title.toLowerCase() ? bill.abstract : null;
  const shownVotes = bill.votes.slice(0, 6);
  const moreVotes = bill.votes.slice(6);
  const shownActions = bill.actions.slice(0, 8);
  const moreActions = bill.actions.slice(8);
  const texts = bill.files.filter((f) => f.kind === "version");
  const documents = bill.files.filter((f) => f.kind !== "version");
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <LevelSync level="state" />
      <Link
        href={`/bills?state=${bill.state}&session=${encodeURIComponent(bill.session)}`}
        className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink"
      >
        <span aria-hidden className="text-[20px] leading-none">‹</span> {place} bills
      </Link>
      <header className="mt-5">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="tabular text-[13px] font-semibold uppercase tracking-wide text-ink-muted">
            {place} · {bill.identifier}
          </span>
          <StateStage state={bill.state} kind={bill.kind} dates={bill} />
        </div>
        <h1 className="mt-2 font-display text-[26px] font-bold leading-tight tracking-tight md:text-[32px]">{bill.title}</h1>
        <p className="mt-2 text-[15px] text-ink-muted">
          {kindLabel(bill.kind)} · {bill.sessionName}
        </p>
      </header>

      <div className="mt-6">
        <Progress bill={bill} />
      </div>

      {summary && (
        <Section title="What it does" aside="The legislature’s own summary">
          <div className="card p-5">
            {summary.length <= 900 ? (
              <p className="whitespace-pre-line text-[15px] leading-relaxed">{summary}</p>
            ) : (
              <details className="group">
                <summary className="cursor-pointer list-none">
                  <p className="line-clamp-6 whitespace-pre-line text-[15px] leading-relaxed group-open:hidden">{summary}</p>
                  <span className="press mt-3 inline-block text-[14px] font-semibold group-open:hidden">Show the full summary</span>
                  <span className="press hidden text-[14px] font-semibold group-open:inline">Hide the full summary</span>
                </summary>
                <p className="mt-3 whitespace-pre-line text-[15px] leading-relaxed">{summary}</p>
              </details>
            )}
          </div>
        </Section>
      )}

      {bill.sponsors.length > 0 && (
        <Section title={bill.sponsors.length === 1 ? "Sponsor" : "Sponsors"} aside={bill.sponsors.length > 1 ? plural(bill.sponsors.length, "sponsor") : undefined}>
          {bill.sponsors.filter((s) => s.party).length > 2 && (
            <div className="card mb-3 p-5">
              <PartyBar counts={byParty} />
            </div>
          )}
          <div className="card overflow-hidden">
            <ul className="divide-y divide-line">
              {(primary.length ? primary : others.slice(0, 5)).map((s, i) => (
                <li key={i}>
                  <StatePersonRow person={s} state={bill.state} right={s.primary ? <Pill tone="strong">Lead sponsor</Pill> : null} />
                </li>
              ))}
            </ul>
            {primary.length > 0 && others.length > 0 && (
              <details className="group border-t border-line">
                <summary className="cursor-pointer list-none px-5 py-3.5 text-[14px] font-semibold transition-colors duration-150 hover:bg-raised">
                  <span className="group-open:hidden">Show {plural(others.length, "cosponsor")}</span>
                  <span className="hidden group-open:inline">Hide cosponsors</span>
                </summary>
                <ul className="divide-y divide-line border-t border-line">
                  {others.map((s, i) => (
                    <li key={i}>
                      <StatePersonRow person={s} state={bill.state} />
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        </Section>
      )}

      {bill.votes.length > 0 && (
        <Section title="Votes" aside={`${bill.votes.length} recorded`}>
          <ul className="grid gap-3 md:grid-cols-2">
            {shownVotes.map((v) => (
              <VoteCard key={v.id} vote={v} bill={bill} />
            ))}
          </ul>
          {moreVotes.length > 0 && (
            <details className="group mt-3">
              <summary className="press cursor-pointer list-none text-[14px] font-semibold">
                <span className="group-open:hidden">Show {plural(moreVotes.length, "earlier vote")}</span>
                <span className="hidden group-open:inline">Hide earlier votes</span>
              </summary>
              <ul className="mt-3 grid gap-3 md:grid-cols-2">
                {moreVotes.map((v) => (
                  <VoteCard key={v.id} vote={v} bill={bill} />
                ))}
              </ul>
            </details>
          )}
        </Section>
      )}

      {bill.actions.length > 0 && (
        <Section title="Timeline" aside={plural(bill.actions.length, "action")}>
          <div className="card p-5">
            <Actions actions={shownActions} state={bill.state} />
            {moreActions.length > 0 && (
              <details className="group mt-3">
                <summary className="press cursor-pointer list-none text-[14px] font-semibold">
                  <span className="group-open:hidden">Show {plural(moreActions.length, "earlier action")}</span>
                  <span className="hidden group-open:inline">Hide earlier actions</span>
                </summary>
                <div className="mt-3">
                  <Actions actions={moreActions} state={bill.state} />
                </div>
              </details>
            )}
          </div>
        </Section>
      )}

      {bill.files.length > 0 && (
        <Section title="Documents">
          <ul className="card divide-y divide-line overflow-hidden">
            {[...texts.map((f) => ({ ...f, label: `Text: ${f.note ?? "Bill text"}` })), ...documents.map((f) => ({ ...f, label: f.note ?? "Document" }))]
              .slice(0, 30)
              .map((f, i) => (
                <li key={i}>
                  <a href={f.url} className="flex items-center justify-between gap-3 px-5 py-3 text-[14px] transition-colors duration-150 hover:bg-raised">
                    <span className="min-w-0 truncate">{f.label}</span>
                    <span className="tabular shrink-0 text-[12px] text-ink-muted">{longDate(f.date)} ↗</span>
                  </a>
                </li>
              ))}
          </ul>
        </Section>
      )}

      {bill.subjects.length > 0 && (
        <Section title="Subjects">
          <div className="flex flex-wrap gap-2">
            {bill.subjects.slice(0, 20).map((s) => (
              <span key={s} className="rounded-full bg-fill px-3 py-1 text-[13px] font-medium">
                {s}
              </span>
            ))}
          </div>
        </Section>
      )}

      <div className="mt-10 flex flex-col items-start justify-between gap-4 md:flex-row md:items-center">
        <SourceDate updated={bill.updated} />
        {bill.url && (
          <a href={bill.url} className="press shrink-0 rounded-full border border-ink px-4 py-2 text-[14px] font-medium hover:bg-surface">
            View on the legislature’s site ↗
          </a>
        )}
      </div>
    </main>
  );
}
