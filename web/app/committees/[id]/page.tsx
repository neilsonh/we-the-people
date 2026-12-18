import { LevelSync } from "@/components/level";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { KindTag, Pill } from "@/components/kind-tag";
import { MeetingItem } from "@/components/meeting";
import { More } from "@/components/more";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { StateCommittee } from "@/components/state-committee";
import { Empty, Section } from "@/components/subpage";
import { committeeName, committeeRole } from "@/lib/committees";
import { clock, plural, shortDate } from "@/lib/format";
import { kindOf, outcome } from "@/lib/legislation";
import { loadCommittee, type AgendaBill, type Seat } from "@/lib/load-committees";
import { loadStateCommittee } from "@/lib/load-state-committees";
import { billLabel, STATE_NAMES } from "@/lib/people";
import { stateCommitteeId } from "@/lib/state-committees";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const stateId = stateCommitteeId((await params).id);
  if (stateId) return { title: (await loadStateCommittee(stateId))?.name ?? "Not found" };
  const committee = await loadCommittee((await params).id);
  return { title: committee ? committeeName(committee.name) : "Not found" };
}

const CHAMBER: Record<string, string> = { house: "House", senate: "Senate", joint: "House and Senate" };

function Side({ title, seats }: { title: string; seats: Seat[] }) {
  if (seats.length === 0) return null;
  return (
    <div className="card self-start overflow-hidden">
      <p className="border-b border-line px-5 py-3.5 text-[15px] font-semibold">
        {title} <span className="tabular font-normal text-ink-faint">{seats.length}</span>
      </p>
      <ul className="divide-y divide-line">
        {seats.map((s) => (
          <li key={s.personId}>
            <Link href={`/people/${s.personId}`} className="flex items-center gap-3 px-5 py-2.5 transition-colors duration-150 hover:bg-raised">
              <PersonPhoto name={s.name} photos={s.photos} party={s.party} size={36} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-[15px] font-semibold leading-tight">{s.name}</p>
                <p className="mt-0.5 truncate text-[12px] text-ink-muted">
                  <span className={`font-medium ${PARTY_TEXT[s.party]}`}>{s.party}</span> · {STATE_NAMES[s.state] ?? s.state}
                </p>
              </div>
              {committeeRole(s.title, s.side) && <Pill tone="strong">{committeeRole(s.title, s.side)}</Pill>}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Agenda({ bill: b }: { bill: AgendaBill }) {
  const status = outcome(kindOf(b.type, b.officialTitle), b.type, b);
  return (
    <li>
      <Link href={`/bills/${b.id}`} className="block px-5 py-3.5 transition-colors duration-150 hover:bg-raised">
        <div className="flex flex-col-reverse items-start justify-between gap-x-3 gap-y-1.5 md:flex-row">
          <p className="line-clamp-2 text-[15px] font-medium leading-snug">{b.title}</p>
          <span className="shrink-0">
            <Pill tone={status.final ? "strong" : status.moved ? "line" : "quiet"}>{status.label}</Pill>
          </span>
        </div>
        <p className="tabular mt-1 text-[12px] text-ink-muted">
          {billLabel(b.type, b.number)} · <KindTag type={b.type} title={b.officialTitle} /> · on the agenda {shortDate(b.date)}
        </p>
      </Link>
    </li>
  );
}

export default async function Committee({ params }: { params: Params }) {
  const stateId = stateCommitteeId((await params).id);
  if (stateId) {
    const committee = await loadStateCommittee(stateId);
    if (!committee) notFound();
    return <StateCommittee committee={committee} />;
  }
  const c = await loadCommittee((await params).id);
  if (!c) notFound();
  const back = c.parent ? { href: `/committees/${c.parent.id}`, label: committeeName(c.parent.name) } : { href: "/committees", label: "Committees" };
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <LevelSync level="federal" />
      <Link href={back.href} className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink">
        <span aria-hidden className="text-[20px] leading-none">‹</span> {back.label}
      </Link>
      <header className="mt-5">
        <p className="text-[13px] font-semibold uppercase tracking-wide text-ink-muted">
          {CHAMBER[c.chamber] ?? ""} {c.parent ? "subcommittee" : "committee"}
        </p>
        <h1 className="mt-1 font-display text-[28px] font-bold leading-tight tracking-tight md:text-[36px]">{committeeName(c.name)}</h1>
        <p className="tabular mt-2 text-[15px] text-ink-muted">
          {[plural(c.seats.length, "member"), c.subcommittees.length ? plural(c.subcommittees.length, "subcommittee") : null].filter(Boolean).join(" · ")}
          {c.url && (
            <>
              {" · "}
              <a href={c.url} className="underline decoration-line underline-offset-4 hover:decoration-ink">
                Official site ↗
              </a>
            </>
          )}
        </p>
      </header>

      <Section title="Coming up">
        {c.upcoming.length === 0 ? (
          <Empty>No meetings scheduled.</Empty>
        ) : (
          <ul className="card divide-y divide-line overflow-hidden">
            {c.upcoming.map((m) => (
              <MeetingItem key={m.id} meeting={m} showCommittee={m.committees[0]?.id !== c.id} />
            ))}
          </ul>
        )}
      </Section>

      {c.bills.length > 0 && (
        <Section title="Working on" aside={c.billCount > c.bills.length ? `Latest ${c.bills.length} of ${c.billCount}` : plural(c.billCount, "bill")}>
          <p className="-mt-2 mb-3 text-[13px] text-ink-faint">On the agenda of its meetings in the past 90 days or coming up.</p>
          <div className="card overflow-hidden">
          <ul className="divide-y divide-line">
            {c.bills.slice(0, 10).map((b) => (
              <Agenda key={b.id} bill={b} />
            ))}
          </ul>
          {c.bills.length > 10 && (
            <More label={`Show ${c.bills.length - 10} more`}>
              {c.bills.slice(10).map((b) => (
                <Agenda key={b.id} bill={b} />
              ))}
            </More>
          )}
          </div>
        </Section>
      )}

      <Section title="Members">
        {c.seats.length === 0 ? (
          <Empty>No members listed.</Empty>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            <Side title="Majority" seats={c.seats.filter((s) => s.side === "majority")} />
            <Side title="Minority" seats={c.seats.filter((s) => s.side !== "majority")} />
          </div>
        )}
      </Section>

      {c.subcommittees.length > 0 && (
        <Section title="Subcommittees">
          <ul className="card divide-y divide-line overflow-hidden">
            {c.subcommittees.map((s) => (
              <li key={s.id}>
                <Link href={`/committees/${s.id}`} className="flex items-center gap-3 px-5 py-3.5 transition-colors duration-150 hover:bg-raised">
                  <div className="min-w-0 flex-1">
                    <p className="text-[15px] font-medium leading-snug">{s.name}</p>
                    <p className="tabular mt-0.5 text-[12px] text-ink-muted">
                      {[plural(s.members, "member"), s.chair ? `chaired by ${s.chair.name}` : null, s.next ? `meets ${clock(s.next)}` : null].filter(Boolean).join(" · ")}
                    </p>
                  </div>
                  <span aria-hidden className="shrink-0 text-ink-faint">›</span>
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {c.recent.length > 0 && (
        <Section title="Recent meetings">
          <ul className="card divide-y divide-line overflow-hidden">
            {c.recent.map((m) => (
              <MeetingItem key={m.id} meeting={m} showCommittee={m.committees[0]?.id !== c.id} />
            ))}
          </ul>
        </Section>
      )}
    </main>
  );
}
