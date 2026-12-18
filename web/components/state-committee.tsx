import { LevelSync } from "@/components/level";
import Link from "next/link";
import { Pill } from "@/components/kind-tag";
import { ListChanged } from "@/components/list-changed";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { Empty, Section } from "@/components/subpage";
import { plural } from "@/lib/format";
import type { StateCommitteePage, StateSeat } from "@/lib/load-state-committees";
import { PARTY_PLURALS, seatLabel, STATE_NAMES, stateChamber } from "@/lib/people";

function Seat({ seat, state }: { seat: StateSeat; state: string }) {
  const body = (
    <>
      <PersonPhoto name={seat.name} photos={seat.photos} party={seat.party ?? "O"} size={36} />
      <div className="min-w-0 flex-1">
        <p className="truncate text-[15px] font-semibold leading-tight">{seat.name}</p>
        {seat.party && seat.chamber && (
          <p className="mt-0.5 truncate text-[12px] text-ink-muted">
            <span className={`font-medium ${PARTY_TEXT[seat.party]}`}>{seat.party}</span> · {stateChamber(state, seat.chamber)} ·{" "}
            {seatLabel({ level: "state", chamber: seat.chamber, state, district: seat.district }).replace(`${STATE_NAMES[state]} `, "")}
          </p>
        )}
      </div>
      {seat.role && <Pill tone="strong">{seat.role}</Pill>}
    </>
  );
  return (
    <li>
      {seat.personId ? (
        <Link href={`/people/${seat.personId}`} className="flex items-center gap-3 px-5 py-2.5 transition-colors duration-150 hover:bg-raised">
          {body}
        </Link>
      ) : (
        <div className="flex items-center gap-3 px-5 py-2.5">{body}</div>
      )}
    </li>
  );
}

export function StateCommittee({ committee: c }: { committee: StateCommitteePage }) {
  const parties = (["R", "D", "I", "O"] as const)
    .map((party) => ({ key: party, title: PARTY_PLURALS[party], seats: c.seats.filter((s) => s.party === party) }))
    .filter((g) => g.seats.length > 0)
    .sort((a, b) => b.seats.length - a.seats.length);
  const unlisted = c.seats.filter((s) => !s.party);
  const groups = unlisted.length ? [...parties, { key: "unlisted", title: "Not on the legislator list yet", seats: unlisted }] : parties;
  const place = STATE_NAMES[c.state] ?? c.state;
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <LevelSync level="state" />
      <Link
        href={`/committees?state=${c.state}`}
        className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink"
      >
        <span aria-hidden className="text-[20px] leading-none">‹</span> {place} committees
      </Link>
      <header className="mt-5">
        <p className="text-[13px] font-semibold uppercase tracking-wide text-ink-muted">
          {place} {c.chamber === "legislature" && !["NE", "DC"].includes(c.state) ? "joint" : stateChamber(c.state, c.chamber)} committee
        </p>
        <h1 className="mt-1 font-display text-[28px] font-bold leading-tight tracking-tight md:text-[36px]">{c.name}</h1>
        <p className="tabular mt-2 text-[15px] text-ink-muted">
          {plural(c.seats.length, "member")}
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
      <Section title="Members">
        {groups.length === 0 ? (
          <Empty>No members listed.</Empty>
        ) : (
          <div className={`grid gap-3 ${groups.length > 1 ? "md:grid-cols-2" : ""}`}>
            {groups.map((g) => (
              <div key={g.key} className="card self-start overflow-hidden">
                <p className="border-b border-line px-5 py-3.5 text-[15px] font-semibold">
                  {groups.length > 1 ? g.title : "Everyone"} <span className="tabular font-normal text-ink-faint">{g.seats.length}</span>
                </p>
                <ul className="divide-y divide-line">
                  {g.seats.map((s) => (
                    <Seat key={s.personId ?? s.name} seat={s} state={c.state} />
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </Section>
      {c.changedOn && (
        <div className="mt-10">
          <ListChanged state={c.state} changedOn={c.changedOn} list="committees" />
        </div>
      )}
    </main>
  );
}
