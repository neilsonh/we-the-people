import { LevelSync } from "@/components/level";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Pill } from "@/components/kind-tag";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { BillLayout, Documents, Dropdown, More, Part, Timeline, WhatItDoes } from "@/components/bill-layout";
import { loadBill, type BillDetail } from "@/lib/load-bill";
import { longDate, plural, shortDate } from "@/lib/format";
import { sameWords, splitSummary } from "@/lib/summary";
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

function stepsOf(bill: BillDetail) {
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
  return steps;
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
  const reports = bill.reports.filter((r) => r.url);
  const reportNote = bill.noReport
    ? `Sent on without a written report, ${longDate(bill.noReport)}`
    : bill.reports.map((r) => r.citation.replace(/,\s*/g, ", ")).join(" · ") || undefined;
  const sentence = sameWords(bill.officialTitle, bill.title) ? null : bill.officialTitle;
  const lastDecision = bill.votes.find((v) => v.decides);
  const votedDown =
    lastDecision && !didPass(lastDecision.result) && !(lastDecision.chamber === "senate" ? bill.passedSenate : bill.passedHouse) ? lastDecision : null;
  const active = bill.cosponsors.filter((c) => !c.withdrawn);
  const byParty = active.reduce<Partial<Record<Party, number>>>((acc, c) => ({ ...acc, [c.party]: (acc[c.party] ?? 0) + 1 }), {});
  const cosponsor = (c: (typeof active)[number]) => (
    <li key={c.personId}>
      <Link href={`/people/${c.personId}`} className="flex items-center gap-3 px-5 py-2.5 transition-colors duration-150 hover:bg-raised">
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
  );
  return (
    <>
      <LevelSync level="federal" />
      <BillLayout
        back={
          bill.sponsor && (
            <Link
              href={`/people/${bill.sponsor.personId}`}
              className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink"
            >
              <span aria-hidden className="text-[20px] leading-none">‹</span> {bill.sponsor.name}
            </Link>
          )
        }
        header={
          <>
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
          </>
        }
        steps={stepsOf(bill)}
        matching={
          bill.twins.length > 0 && (
            <ul className="card divide-y divide-line overflow-hidden">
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
          )
        }
        does={{
          content: (
            <WhatItDoes
              sentence={sentence}
              summary={summary}
              source={["Congressional Research Service", bill.summary?.label].filter(Boolean).join(" · ")}
              fullText={bill.fullText}
            />
          ),
        }}
        sponsor={{
          content: bill.sponsor && (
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
          ),
        }}
        cosponsors={{
          missing: "None",
          aside: (["R", "D", "I"] as Party[])
            .filter((p) => byParty[p])
            .map((p) => `${byParty[p]} ${p}`)
            .join(" · "),
          content: active.length > 0 && (
            <Dropdown show={`Show ${plural(active.length, "cosponsor")}`} hide="Hide cosponsors">
              <ul className="grid sm:grid-cols-2">{active.map(cosponsor)}</ul>
            </Dropdown>
          ),
        }}
        words={{
          content: (bill.statements.length > 0 || bill.reports.length > 0 || bill.noReport || bill.purposes.length > 0) && (
            <div className="space-y-6">
              <Part title="Statements in Congress">
                {bill.statements.length > 0 && (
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
                )}
              </Part>
              <Part title="The committee’s reasons" missing={reportNote}>
                {reports.length > 0 && (
                  <div className="space-y-3">
                    {reports.map((r) => (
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
                )}
              </Part>
              <Part title="Purpose written in the bill">
                {bill.purposes.length > 0 && (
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
                )}
              </Part>
            </div>
          ),
        }}
        votes={{
          aside: bill.votes.length > 0 ? `${bill.votes.length} recorded` : undefined,
          content:
            bill.votes.length > 0 || bill.uncounted.length > 0 ? (
              <div className="space-y-3">
                <ul className="card divide-y divide-line overflow-hidden">
                  {bill.uncounted.map((p) => (
                    <li key={p.chamber} className="px-5 py-4">
                      <p className="text-[15px] font-medium leading-snug">
                        {isResolution(bill.type) ? "Adopted by" : "Passed"} the {p.chamber === "senate" ? "Senate" : "House"} {p.how}
                      </p>
                      <p className="mt-0.5 text-[12px] text-ink-muted">{longDate(p.date)} · Nobody’s individual vote was recorded</p>
                    </li>
                  ))}
                  {bill.votes.slice(0, 6).map((v) => (
                    <VoteCard key={v.id} vote={v} />
                  ))}
                </ul>
                {bill.votes.length > 6 && (
                  <More label={`Show ${plural(bill.votes.length - 6, "earlier vote")}`} less="Hide earlier votes">
                    <ul className="card divide-y divide-line overflow-hidden">
                      {bill.votes.slice(6).map((v) => (
                        <VoteCard key={v.id} vote={v} />
                      ))}
                    </ul>
                  </More>
                )}
              </div>
            ) : null,
        }}
        lobbying={{
          aside: bill.lobbying.filings > 0 ? `${plural(bill.lobbying.filings, "report")} · ${plural(bill.lobbying.clients, "organization")}` : undefined,
          content:
            bill.lobbying.filings > 0 ? (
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
            ) : null,
        }}
        timeline={{ aside: bill.actions.length > 0 ? plural(bill.actions.length, "action") : undefined, content: bill.actions.length > 0 && <Timeline actions={bill.actions.map(({ date, text }) => ({ date, text }))} /> }}
        documents={{
          content: bill.texts.length + bill.costs.length > 0 && (
            <Documents
              files={[
                ...bill.texts.map((t) => ({ label: `Text: ${t.name}`, date: t.date, url: t.url })),
                ...bill.costs.map((c) => ({ label: `CBO cost estimate: ${c.title}`, date: c.date, url: c.url })),
              ]}
            />
          ),
        }}
        footer={
          bill.url && (
            <div className="mt-8 flex justify-end">
              <a href={bill.url} className="press rounded-full border border-ink px-4 py-2 text-[14px] font-medium hover:bg-surface">
                View on Congress.gov ↗
              </a>
            </div>
          )
        }
      />
    </>
  );
}
