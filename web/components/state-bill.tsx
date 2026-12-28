import { LevelSync } from "@/components/level";
import Link from "next/link";
import { Pill } from "@/components/kind-tag";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { BillLayout, Documents, Dropdown, More, Timeline, WhatItDoes } from "@/components/bill-layout";
import { longDate, plural, shortDate } from "@/lib/format";
import type { StateBillPage, StateBillRow, StatePersonRef, StateVote } from "@/lib/load-state-bills";
import { splitSummary } from "@/lib/summary";
import { seatLabel, STATE_NAMES, stateChamber, type Party } from "@/lib/people";
import { describedText, hasOneChamber, isStateResolution, kindLabel, lawDate, provisions, signer, slugOf, stateOutcome, vetoStands, type Provision, type StateDates } from "@/lib/state-bills";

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

function stepsOf(bill: StateBillPage) {
  const verb = isStateResolution(bill.kind) ? "Adopted by the" : "Passed the";
  const one = bill.chamber === "legislature" || bill.passedLegislature;
  const lower: [string, string | null] = [`${verb} ${stateChamber(bill.state, "lower")}`, bill.passedLower];
  const upper: [string, string | null] = [`${verb} ${stateChamber(bill.state, "upper")}`, bill.passedUpper];
  const chambers: [string, string | null][] = one
    ? [[hasOneChamber(bill.state) ? `${verb} ${stateChamber(bill.state, "legislature")}` : verb.split(" ")[0], bill.passedLegislature]]
    : bill.chamber === "upper"
      ? [upper, lower]
      : [lower, upper];
  const steps: [string, string | null][] = [["Introduced", bill.introduced], ...chambers];
  if (vetoStands(bill)) steps.push(["Vetoed", bill.vetoed]);
  else if (!isStateResolution(bill.kind) || lawDate(bill))
    steps.push([bill.becameLaw ? "Became law" : `Signed by the ${signer(bill.state)}`, lawDate(bill)]);
  return steps;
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

const PROVISIONS_SHOWN = 8;

function Provisions({ items }: { items: Provision[] }) {
  return (
    <ul className="space-y-2">
      {items.map((p, i) => (
        <li key={i} className="flex gap-2.5" style={{ paddingLeft: (p.depth ?? 0) * 20 }}>
          {p.depth !== null && <span aria-hidden className="mt-[9px] h-[5px] w-[5px] shrink-0 rounded-full bg-ink-faint" />}
          <span className="min-w-0">{p.text}</span>
        </li>
      ))}
    </ul>
  );
}

function Description({ general, items }: { general: string | null; items: Provision[] }) {
  const cut = items.length > PROVISIONS_SHOWN + 2 ? PROVISIONS_SHOWN : items.length;
  return (
    <div className="space-y-3 text-[15px] leading-relaxed">
      {general && <p className="whitespace-pre-line">{general}</p>}
      {items.length > 0 && <Provisions items={items.slice(0, cut)} />}
      {cut < items.length && (
        <More label={`Show ${items.length - cut} more`}>
          <Provisions items={items.slice(cut)} />
        </More>
      )}
    </div>
  );
}

export function StateBill({ bill }: { bill: StateBillPage }) {
  const place = STATE_NAMES[bill.state] ?? bill.state;
  const marked = bill.sponsors.some((s) => s.primary);
  const leads = marked ? bill.sponsors.filter((s) => s.primary) : bill.sponsors;
  const others = marked ? bill.sponsors.filter((s) => !s.primary) : [];
  const people = (list: typeof bill.sponsors) => (
    <ul className="divide-y divide-line">
      {list.map((s, i) => (
        <li key={i}>
          <StatePersonRow person={s} state={bill.state} />
        </li>
      ))}
    </ul>
  );
  const byParty = others.reduce<Partial<Record<Party, number>>>((acc, s) => (s.party ? { ...acc, [s.party]: (acc[s.party] ?? 0) + 1 } : acc), {});
  const summary = bill.abstract && SUMMARY_NOTE.test(bill.abstractNote ?? "") && bill.abstract.toLowerCase() !== bill.title.toLowerCase() ? bill.abstract : null;
  const items = provisions(bill.highlights);
  const described = Boolean(bill.general || items.length);
  const shownVotes = bill.votes.slice(0, 6);
  const moreVotes = bill.votes.slice(6);
  const texts = bill.files.filter((f) => f.kind === "version");
  const latestText = texts.reduce<(typeof texts)[number] | null>((best, f) => (best && (best.date ?? "") > (f.date ?? "") ? best : f), null);
  const documents = bill.files.filter((f) => f.kind !== "version");
  return (
    <>
      <LevelSync level="state" />
      <BillLayout
        back={
          <Link
            href={`/bills?state=${bill.state}&session=${encodeURIComponent(bill.session)}`}
            className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink"
          >
            <span aria-hidden className="text-[20px] leading-none">‹</span> {place} bills
          </Link>
        }
        header={
          <>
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
            {bill.subjects.length > 0 && <p className="mt-2 text-[13px] text-ink-faint">{bill.subjects.slice(0, 20).join(" · ")}</p>}
          </>
        }
        steps={stepsOf(bill)}
        matching={null}
        does={{
          content: (
            <WhatItDoes
              sentence={null}
              summary={summary ? splitSummary(summary) : null}
              source={described ? "From the bill’s own text" : "The legislature’s own summary"}
              fullText={describedText(bill.version, texts.map((f) => f.url)) ?? latestText?.url ?? null}
            >
              {described ? <Description general={bill.general} items={items} /> : null}
            </WhatItDoes>
          ),
        }}
        sponsor={{
          aside: leads.length > 1 ? plural(leads.length, "sponsor") : undefined,
          content: leads.length > 0 && (
            <div className="space-y-3">
              <div className="card overflow-hidden">{people(leads.slice(0, 5))}</div>
              {leads.length > 5 && (
                <Dropdown show={`Show ${plural(leads.length - 5, "more sponsor")}`} hide="Hide sponsors">
                  {people(leads.slice(5))}
                </Dropdown>
              )}
            </div>
          ),
        }}
        cosponsors={{
          missing: bill.sponsors.length > 0 ? "None" : undefined,
          aside: (["R", "D", "I", "O"] as Party[])
            .filter((p) => byParty[p])
            .map((p) => `${byParty[p]} ${p}`)
            .join(" · "),
          content: others.length > 0 && (
            <Dropdown show={`Show ${plural(others.length, "cosponsor")}`} hide="Hide cosponsors">
              {people(others)}
            </Dropdown>
          ),
        }}
        votes={{
          aside: bill.votes.length > 0 ? `${bill.votes.length} recorded` : undefined,
          content: bill.votes.length > 0 && (
            <>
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
            </>
          ),
        }}
        timeline={{
          aside: bill.actions.length > 0 ? plural(bill.actions.length, "action") : undefined,
          content: bill.actions.length > 0 && (
            <Timeline
              actions={bill.actions.map((a) => ({ date: a.date, text: a.text, note: a.chamber && a.chamber !== "legislature" ? stateChamber(bill.state, a.chamber) : null }))}
            />
          ),
        }}
        documents={{
          content: bill.files.length > 0 && (
            <Documents
              files={[...texts.map((f) => ({ ...f, label: `Text: ${f.note ?? "Bill text"}` })), ...documents.map((f) => ({ ...f, label: f.note ?? "Document" }))].slice(0, 30)}
            />
          ),
        }}
        footer={
          <div className="mt-10 flex flex-col items-start justify-between gap-4 md:flex-row md:items-center">
            <SourceDate updated={bill.updated} />
            {bill.url && (
              <a href={bill.url} className="press shrink-0 rounded-full border border-ink px-4 py-2 text-[14px] font-medium hover:bg-surface">
            View on the legislature’s site ↗
              </a>
            )}
          </div>
        }
      />
    </>
  );
}
