import type { Metadata } from "next";
import Link from "next/link";
import { PARTY_TEXT } from "@/components/party-bar";
import { LevelSwitch } from "@/components/register-controls";
import { StateCommittees, StatePicker } from "@/components/state-committees";
import { PersonPhoto } from "@/components/person-photo";
import { Section } from "@/components/subpage";
import { committeeName } from "@/lib/committees";
import { clock, plural } from "@/lib/format";
import { loadCommitteeList, type CommitteeCard, type Seat } from "@/lib/load-committees";
import { STATE_NAMES } from "@/lib/people";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Committees" };

const CHAMBERS = [
  ["house", "House"],
  ["senate", "Senate"],
  ["joint", "Both chambers together"],
] as const;

function Leader({ seat, role }: { seat: Seat; role: string }) {
  return (
    <div className="flex min-w-0 items-center gap-2.5">
      <PersonPhoto name={seat.name} photos={seat.photos} party={seat.party} size={32} />
      <div className="min-w-0">
        <p className="truncate text-[13px] font-semibold leading-tight">{seat.name}</p>
        <p className="truncate text-[12px] text-ink-muted">
          <span className={`font-medium ${PARTY_TEXT[seat.party]}`}>{seat.party}</span> · {role}
        </p>
      </div>
    </div>
  );
}

function Card({ committee: c }: { committee: CommitteeCard }) {
  return (
    <li>
      <Link href={`/committees/${c.id}`} className="card press flex h-full flex-col p-5 hover:bg-raised">
        <p className="text-[17px] font-semibold leading-snug">{committeeName(c.name)}</p>
        <p className="tabular mt-1 text-[13px] text-ink-muted">
          {[plural(c.members, "member"), c.subcommittees ? plural(c.subcommittees, "subcommittee") : null].filter(Boolean).join(" · ")}
        </p>
        {c.next && <p className="tabular mt-1 text-[13px] font-medium">Meets {clock(c.next)}</p>}
        {(c.chair || c.ranking) && (
          <div className="mt-auto grid grid-cols-2 gap-3 pt-4">
            {c.chair && <Leader seat={c.chair} role="Chair" />}
            {c.ranking && <Leader seat={c.ranking} role="Top minority" />}
          </div>
        )}
      </Link>
    </li>
  );
}

async function Congress() {
  const all = await loadCommitteeList();
  return CHAMBERS.map(([value, label]) => {
    const list = all.filter((c) => c.chamber === value);
    return (
      list.length > 0 && (
        <Section key={value} title={label} aside={plural(list.length, "committee")}>
          <ul className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {list.map((c) => (
              <Card key={c.id} committee={c} />
            ))}
          </ul>
        </Section>
      )
    );
  });
}

type Search = Promise<Record<string, string | string[] | undefined>>;

export default async function Committees({ searchParams }: { searchParams: Search }) {
  const { level, state } = await searchParams;
  const states = level === "state";
  const chosen = typeof state === "string" && STATE_NAMES[state.toUpperCase()] ? state.toUpperCase() : "";
  return (
    <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">Committees</h1>
      <p className="mt-1 max-w-2xl text-[15px] leading-relaxed text-ink-muted">
        Most bills go to a committee first. It can hold hearings, rewrite the bill, send it on to a full vote, or never act on it.
      </p>
      <div className="mt-5">
        <LevelSwitch level={states ? "state" : "federal"} />
      </div>
      {!states ? <Congress /> : chosen ? <StateCommittees state={chosen} /> : <StatePicker />}
    </main>
  );
}
