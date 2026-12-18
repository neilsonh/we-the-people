import { LevelSync } from "@/components/level";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Pill } from "@/components/kind-tag";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { Section } from "@/components/subpage";
import { loadBill, type BillDetail } from "@/lib/load-bill";
import { shortDate } from "@/lib/format";
import { sameWords, shorten, splitSummary } from "@/lib/summary";
import { canBecomeLaw, didPass, isResolution, kindEffect, kindMeaning, kindName, kindOf, outcome } from "@/lib/legislation";
import { clientHref, firmHref } from "@/lib/lobbying";
import { billLabel, ordinal, partyCode, STATE_NAMES, type Party } from "@/lib/people";
import { StateBill } from "@/components/state-bill";
import { loadStateBill } from "@/lib/load-state-bills";
import { stateBillId } from "@/lib/state-bills";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const stateId = stateBillId((await params).id);
  if (stateId) {
    const found = await loadStateBill(stateId);
    return { title: found ? `${found.identifier} · ${STATE_NAMES[found.state] ?? found.state}` : "Not found" };
  }
  const bill = await loadBill((await params).id);
  return { title: bill ? billLabel(bill.type, bill.number) : "Not found" };
}

function longDate(date: string | null) {
  if (!date) return null;
  return new Date(`${date.slice(0, 10)}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
}

function Progress({ bill }: { bill: BillDetail }) {
  const kind = kindOf(bill.type, bill.officialTitle);
  const senateFirst = bill.type.startsWith("s");
  const verb = kind === "simple" || kind === "concurrent" ? "Adopted by" : "Passed";
  const house: [string, string | null] = [`${verb} ${kind === "bill" || kind === "joint" || kind === "amendment" ? "" : "the "}House`, bill.passedHouse];
  const senate: [string, string | null] = [house[0].replace("House", "Senate"), bill.passedSenate];
  const chambers = kind === "simple" ? [senateFirst ? senate : house] : senateFirst ? [senate, house] : [house, senate];
  const steps: [string, string | null][] = [["Introduced", bill.introduced], ...chambers];
  if (kind === "amendment") steps.push(["To the states", bill.passedHouse && bill.passedSenate ? [bill.passedHouse, bill.passedSenate].sort()[1] : null]);
  if (canBecomeLaw(kind))
    steps.push(["To the president", bill.toPresident], [bill.vetoed && !bill.becameLaw ? "Vetoed" : "Became law", bill.becameLaw ?? bill.vetoed]);
  const reached = steps.filter(([, date]) => date).length;
  return (
    <ol className="card grid gap-0 p-5" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0, 1fr))` }}>
      {steps.map(([label, date], i) => {
        const done = Boolean(date);
        return (
          <li key={label} className="relative flex flex-col items-center text-center">
            {i > 0 && <span className={`absolute right-1/2 top-[7px] h-[2px] w-full ${i < reached ? "bg-ink" : "bg-fill"}`} aria-hidden />}
            <span className={`relative z-10 h-4 w-4 rounded-full border-2 ${done ? "border-ink bg-ink" : "border-ink-faint bg-surface"}`} />
            <span className={`mt-2 text-[12px] font-semibold leading-tight md:text-[13px] ${done ? "text-ink" : "text-ink-faint"}`}>{label}</span>
            <span className="tabular mt-0.5 text-[11px] text-ink-muted md:text-[12px]">{longDate(date) ?? "—"}</span>
          </li>
        );
      })}
    </ol>
  );
}

function Paragraphs({ items, shown, more }: { items: string[]; shown: number; more: string }) {
  const first = items.slice(0, shown);
  const rest = items.slice(shown);
  return (
    <div className="space-y-3 text-[15px] leading-relaxed">
      {first.map((p, i) => (
        <p key={i}>{p}</p>
      ))}
      {rest.length > 0 && (
        <details className="group">
          <summary className="press cursor-pointer list-none text-[14px] font-semibold">
            <span className="group-open:hidden">{more}</span>
            <span className="hidden group-open:inline">Show less</span>
          </summary>
          <div className="mt-3 space-y-3">
            {rest.map((p, i) => (
              <p key={i}>{p}</p>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

const MORE = "press cursor-pointer list-none text-[14px] font-semibold";

function Sentence({ text }: { text: string }) {
  const short = shorten(text);
  if (!short) return <p className="text-[17px] leading-relaxed">{text}</p>;
  return (
    <details className="group">
      <summary className="cursor-pointer list-none text-[17px] leading-relaxed">
        <span className="group-open:hidden">
          {short} <span className="text-[14px] font-semibold">Show all</span>
        </span>
        <span className="hidden group-open:inline">{text}</span>
      </summary>
    </details>
  );
}

const PARTY_BAR: Record<Party, string> = { R: "bg-rep", D: "bg-dem", I: "bg-ind", O: "bg-oth" };

function VoteCard({ vote }: { vote: BillDetail["votes"][number] }) {
  const total = vote.yea + vote.nay || 1;
  return (
    <li className="px-5 py-4">
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-[15px] font-medium leading-snug">{vote.question}</p>
        <span className="tabular shrink-0 text-[15px] font-semibold">
          {vote.yea}–{vote.nay}
        </span>
      </div>
      <p className="mt-0.5 text-[12px] text-ink-muted">
        {vote.chamber === "senate" ? "Senate" : "House"} · {longDate(vote.date)}
        {vote.result ? ` · ${vote.result}` : ""}
      </p>
      <div className="mt-3 flex h-2 overflow-hidden rounded-full bg-fill">
        <div className="bg-ink" style={{ width: `${(vote.yea / total) * 100}%` }} />
      </div>
      <div className="tabular mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-ink-muted">
        {vote.parties
          .filter((p) => p.yea + p.nay > 0)
          .map((p) => {
            const code = partyCode("federal", p.party);
            return (
              <span key={p.party} className="flex items-center gap-1.5">
                <span className={`h-2 w-2 rounded-full ${PARTY_BAR[code]}`} />
                <span className={`font-semibold ${PARTY_TEXT[code]}`}>{code}</span> {p.yea} yes, {p.nay} no
              </span>
            );
          })}
      </div>
    </li>
  );
}

export default async function BillPage({ params }: { params: Params }) {
  const stateId = stateBillId((await params).id);
  if (stateId) {
    const found = await loadStateBill(stateId);
    if (!found) notFound();
    return <StateBill bill={found} />;
  }
  const bill = await loadBill((await params).id);
  if (!bill) notFound();
  const kind = kindOf(bill.type, bill.officialTitle);
  const status = outcome(kind, bill.type, bill);
  const summary = bill.summary && splitSummary(bill.summary.text);
  const sentence = sameWords(bill.officialTitle, bill.title) ? null : bill.officialTitle;
  const summaryRest = summary ? (sentence ? [...summary.lead, ...summary.rest] : summary.rest) : [];
  const lastDecision = bill.votes.find((v) => v.decides);
  const votedDown =
    lastDecision && !didPass(lastDecision.result) && !(lastDecision.chamber === "senate" ? bill.passedSenate : bill.passedHouse) ? lastDecision : null;
  const active = bill.cosponsors.filter((c) => !c.withdrawn);
  const byParty = active.reduce<Partial<Record<Party, number>>>((acc, c) => ({ ...acc, [c.party]: (acc[c.party] ?? 0) + 1 }), {});
  const shownActions = bill.actions.slice(0, 8);
  const moreActions = bill.actions.slice(8);
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <LevelSync level="federal" />
      {bill.sponsor && (
        <Link
          href={`/people/${bill.sponsor.personId}`}
          className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink"
        >
          <span aria-hidden className="text-[20px] leading-none">‹</span> {bill.sponsor.name}
        </Link>
      )}

      <header className="mt-5">
        <p className="tabular text-[13px] font-semibold uppercase tracking-wide text-ink-muted">
          {billLabel(bill.type, bill.number)} · {ordinal(bill.congress)} Congress{bill.policy ? ` · ${bill.policy}` : ""}
        </p>
        <h1 className="mt-2 font-display text-[28px] font-bold leading-tight tracking-tight md:text-[36px]">{bill.title}</h1>
        {bill.lawNumber && <p className="mt-2 text-[15px] font-semibold">Public Law {bill.lawNumber}</p>}
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Pill tone="line">
            {kindName(kind, bill.type)} · {bill.becameLaw ? "now law" : kindEffect(kind)}
          </Pill>
          {(status.moved || !votedDown) && <Pill tone={status.final ? "strong" : "quiet"}>{status.label}</Pill>}
          {votedDown && (
            <Pill tone="line">
              Failed in the {votedDown.chamber === "senate" ? "Senate" : "House"} {shortDate(votedDown.date)}
            </Pill>
          )}
        </div>
        <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-ink-muted">{kindMeaning(kind, bill.type)}</p>
      </header>

      <div className="mt-6">
        <Progress bill={bill} />
      </div>

      {(sentence || summary || bill.twins.length > 0) && (
        <Section title="What it does">
          {(sentence || summary || bill.fullText) && <div className="card space-y-3 p-5">
            {sentence && <Sentence text={sentence} />}
            {!sentence && summary?.lead.map((p, i) => (
              <p key={i} className="whitespace-pre-line text-[17px] leading-relaxed">
                {p}
              </p>
            ))}
            {summaryRest.length > 0 && (
              <details className="group">
                <summary className={MORE}>
                  <span className="group-open:hidden">Read the full summary</span>
                  <span className="hidden group-open:inline">Show less</span>
                </summary>
                <div className="mt-3 space-y-3 text-[15px] leading-relaxed text-ink-muted">
                  {bill.summary?.label && <p className="text-[13px] text-ink-faint">Congressional Research Service · {bill.summary.label}</p>}
                  {summaryRest.map((p, i) => (
                    <p key={i} className="whitespace-pre-line">
                      {p}
                    </p>
                  ))}
                </div>
              </details>
            )}
            {!summary && bill.fullText && (
              <a href={bill.fullText} className="press inline-block text-[14px] font-semibold">
                Read the full text ↗
              </a>
            )}
          </div>}
          {bill.twins.length > 0 && (
            <ul className="card mt-3 divide-y divide-line overflow-hidden">
              {bill.twins.map((twin) => (
                <li key={twin.id}>
                  <Link href={`/bills/${twin.id}`} className="flex items-center gap-3 px-5 py-3.5 transition-colors duration-150 hover:bg-raised">
                    <div className="min-w-0 flex-1">
                      <p className="text-[15px] font-medium">
                        Matching {twin.type.startsWith("s") ? "Senate" : "House"} {isResolution(twin.type) ? "resolution" : "bill"}, {billLabel(twin.type, twin.number)}
                      </p>
                      <p className="tabular text-[13px] text-ink-muted">
                        {outcome(kindOf(twin.type, bill.officialTitle), twin.type, twin).label}
                        {twin.lobbied > 0 ? ` · ${twin.lobbied.toLocaleString("en-US")} lobbying ${twin.lobbied === 1 ? "report" : "reports"}` : ""}
                      </p>
                    </div>
                    <span aria-hidden className="text-[20px] text-ink-faint">›</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Section>
      )}

      {bill.sponsor && (
        <Section title="Sponsor">
          <Link href={`/people/${bill.sponsor.personId}`} className="card press flex items-center gap-4 p-4">
            <PersonPhoto name={bill.sponsor.name} photos={bill.sponsor.photos} party={bill.sponsor.party} size={52} />
            <div className="min-w-0 flex-1">
              <p className="text-[16px] font-semibold">{bill.sponsor.name}</p>
              <p className="text-[13px] text-ink-muted">
                <span className={`font-medium ${PARTY_TEXT[bill.sponsor.party]}`}>{bill.sponsor.party}</span> ·{" "}
                {bill.sponsor.chamber === "senate" ? "Senator" : "Representative"}, {STATE_NAMES[bill.sponsor.state] ?? bill.sponsor.state}
                {bill.introduced ? ` · introduced ${longDate(bill.introduced)}` : ""}
              </p>
            </div>
            <span aria-hidden className="text-[20px] text-ink-faint">›</span>
          </Link>
        </Section>
      )}

      {bill.statements.length > 0 && (
        <Section title="In their words" aside={`${bill.statements.length} ${bill.statements.length === 1 ? "statement" : "statements"}`}>
          <div className="space-y-3">
            {bill.statements.map((st, i) => (
              <article key={i} className="card p-5">
                <div className="flex items-center gap-3">
                  {st.speakers.slice(0, 3).map((sp) => (
                    <Link key={sp.personId} href={`/people/${sp.personId}`} className="press flex items-center gap-2">
                      <PersonPhoto name={sp.name} photos={sp.photos} party={sp.party} size={32} />
                      <span className="text-[14px] font-semibold">{sp.name}</span>
                    </Link>
                  ))}
                  <span className="ml-auto shrink-0 text-[12px] text-ink-muted">{longDate(st.day)}</span>
                </div>
                <p className="mt-2 text-[12px] font-medium uppercase tracking-wide text-ink-faint">{st.title}</p>
                <div className="mt-2">
                  <Paragraphs items={st.paragraphs} shown={2} more="Read the full statement" />
                </div>
                {st.url && (
                  <a href={st.url} className="mt-3 inline-block text-[13px] text-ink-muted underline decoration-line underline-offset-4 hover:decoration-ink">
                    Congressional Record ↗
                  </a>
                )}
              </article>
            ))}
          </div>
        </Section>
      )}

      {bill.reports.some((r) => r.url) && (
        <Section title={bill.reports.some((r) => r.sections.length > 0) ? "Why the committee backed it" : "Committee report"}>
          <div className="space-y-3">
            {bill.reports
              .filter((r) => r.url)
              .map((r) => (
                <article key={r.citation} className="card p-5">
                  {r.sections.map((sec) => (
                    <div key={sec.heading} className="mb-5 last:mb-0">
                      <h3 className="text-[13px] font-semibold uppercase tracking-wide text-ink-muted">{sec.heading}</h3>
                      <div className="mt-2">
                        <Paragraphs items={sec.paragraphs} shown={2} more={`Read more (${sec.paragraphs.length - 2} paragraphs)`} />
                      </div>
                    </div>
                  ))}
                  {r.url && (
                    <a href={r.url} className="mt-1 inline-block text-[13px] text-ink-muted underline decoration-line underline-offset-4 hover:decoration-ink">
                      {r.sections.length > 0 ? r.citation : `Read the committee’s report, ${r.citation}`} ↗
                    </a>
                  )}
                </article>
              ))}
          </div>
        </Section>
      )}

      {bill.noReport && (
        <Section title="Committee report">
          <p className="card px-5 py-4 text-[15px] text-ink-muted">
            The committee sent this on without a written report, {longDate(bill.noReport)}.
          </p>
        </Section>
      )}

      {bill.purposes.length > 0 && (
        <Section title={canBecomeLaw(kind) ? "What the bill says it’s for" : "What it says it’s for"}>
          <ul className="card divide-y divide-line overflow-hidden">
            {bill.purposes.map((pur, i) => (
              <li key={i}>
                <details className="group px-5 py-3.5">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-[15px] font-medium">
                    {pur.heading}
                    <span aria-hidden className="text-ink-faint transition-transform duration-200 group-open:rotate-90">›</span>
                  </summary>
                  <p className="mt-2 whitespace-pre-line text-[14px] leading-relaxed text-ink-muted">{pur.text}</p>
                </details>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {(bill.votes.length > 0 || bill.uncounted.length > 0) && (
        <Section title="Votes" aside={bill.votes.length > 0 ? `${bill.votes.length} recorded` : undefined}>
          <ul className="card divide-y divide-line overflow-hidden">
            {bill.uncounted.map((p) => (
              <li key={p.chamber} className="px-5 py-4">
                <p className="text-[15px] font-medium leading-snug">
                  {isResolution(bill.type) ? "Adopted by" : "Passed"} the {p.chamber === "senate" ? "Senate" : "House"} {p.how}
                </p>
                <p className="mt-0.5 text-[12px] text-ink-muted">{longDate(p.date)} · Nobody’s individual vote was recorded</p>
              </li>
            ))}
            {bill.votes.map((v) => (
              <VoteCard key={v.id} vote={v} />
            ))}
          </ul>
        </Section>
      )}

      <Section
        title="Cosponsors"
        aside={
          active.length
            ? (["R", "D", "I"] as Party[])
                .filter((p) => byParty[p])
                .map((p) => `${byParty[p]} ${p}`)
                .join(" · ")
            : undefined
        }
      >
        {active.length === 0 ? (
          <p className="card px-5 py-6 text-center text-[15px] text-ink-muted">No cosponsors.</p>
        ) : (
          <ul className="grid gap-2 sm:grid-cols-2">
            {active.map((c) => (
              <li key={c.personId}>
                <Link href={`/people/${c.personId}`} className="card press flex items-center gap-3 px-3 py-2.5">
                  <PersonPhoto name={c.name} photos={c.photos} party={c.party} size={36} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[14px] font-semibold">{c.name}</p>
                    <p className="truncate text-[12px] text-ink-muted">
                      <span className={`font-medium ${PARTY_TEXT[c.party]}`}>{c.party}</span> · {STATE_NAMES[c.state] ?? c.state}
                      {c.original ? " · original" : ""}
                    </p>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {bill.lobbying.filings > 0 && (
        <Section title="Lobbying" aside={`${bill.lobbying.filings.toLocaleString("en-US")} reports · ${bill.lobbying.clients.toLocaleString("en-US")} organizations`}>
          <div className="grid gap-3 md:grid-cols-2">
            <div className="card overflow-hidden">
              <p className="px-5 pt-4 text-[13px] font-semibold uppercase tracking-wide text-ink-muted">Who paid</p>
              <ul className="mt-1 divide-y divide-line">
                {bill.lobbying.top.map((c) => (
                  <li key={c.client}>
                    <Link href={clientHref(c.client)} className="flex items-baseline justify-between gap-3 px-5 py-2.5 text-[14px] transition-colors duration-150 hover:bg-raised">
                      <span className="min-w-0 truncate">{c.client}</span>
                      <span className="tabular shrink-0 text-ink-muted">{c.filings} {c.filings === 1 ? "report" : "reports"}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
            {bill.lobbying.firms.length > 0 && (
              <div className="card self-start overflow-hidden">
                <p className="px-5 pt-4 text-[13px] font-semibold uppercase tracking-wide text-ink-muted">Firms hired</p>
                <ul className="mt-1 divide-y divide-line">
                  {bill.lobbying.firms.map((f) => (
                    <li key={f.id}>
                      <Link href={firmHref(f.id)} className="flex items-baseline justify-between gap-3 px-5 py-2.5 text-[14px] transition-colors duration-150 hover:bg-raised">
                        <span className="min-w-0 truncate">{f.name}</span>
                        <span className="tabular shrink-0 text-ink-muted">{f.clients} {f.clients === 1 ? "client" : "clients"}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </Section>
      )}

      {bill.actions.length > 0 && (
        <Section title="Timeline" aside={`${bill.actions.length} actions`}>
          <div className="card p-5">
            <ol className="space-y-3">
              {shownActions.map((a, i) => (
                <li key={i} className="flex gap-4 text-[14px]">
                  <span className="tabular w-24 shrink-0 text-ink-muted">{longDate(a.date)}</span>
                  <span className="leading-snug">{a.text}</span>
                </li>
              ))}
            </ol>
            {moreActions.length > 0 && (
              <details className="group mt-3">
                <summary className="press cursor-pointer list-none text-[14px] font-semibold">
                  <span className="group-open:hidden">Show {moreActions.length} earlier actions</span>
                  <span className="hidden group-open:inline">Hide earlier actions</span>
                </summary>
                <ol className="mt-3 space-y-3">
                  {moreActions.map((a, i) => (
                    <li key={i} className="flex gap-4 text-[14px]">
                      <span className="tabular w-24 shrink-0 text-ink-muted">{longDate(a.date)}</span>
                      <span className="leading-snug">{a.text}</span>
                    </li>
                  ))}
                </ol>
              </details>
            )}
          </div>
        </Section>
      )}

      {(bill.texts.length > 0 || bill.costs.length > 0) && (
        <Section title="Documents">
          <ul className="card divide-y divide-line overflow-hidden">
            {[...bill.texts.map((t) => ({ label: `Text: ${t.name}`, date: t.date, url: t.url })), ...bill.costs.map((c) => ({ label: `CBO cost estimate: ${c.title}`, date: c.date, url: c.url }))].map((d, i) => (
              <li key={i}>
                <a href={d.url ?? undefined} className="flex items-center justify-between gap-3 px-5 py-3 text-[14px] transition-colors duration-150 hover:bg-raised">
                  <span className="min-w-0 truncate">{d.label}</span>
                  <span className="tabular shrink-0 text-[12px] text-ink-muted">{longDate(d.date)} ↗</span>
                </a>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {bill.url && (
        <div className="mt-8 flex justify-end">
          <a href={bill.url} className="press rounded-full border border-ink px-4 py-2 text-[14px] font-medium hover:bg-surface">
            View on Congress.gov ↗
          </a>
        </div>
      )}
    </main>
  );
}
