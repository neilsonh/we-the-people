import Link from "next/link";
import { ListChanged } from "@/components/list-changed";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { StateBillsLink } from "@/components/state-bills-link";
import { StateSelect } from "@/components/state-select";
import { Empty, Section } from "@/components/subpage";
import { plural } from "@/lib/format";
import { loadStateCommitteeCounts, loadStateCommittees, type StateCommitteeCard, type StateSeat } from "@/lib/load-state-committees";
import { STATE_NAMES, stateChamber } from "@/lib/people";

const CHAMBERS = ["lower", "upper", "legislature"];

function Leader({ seat }: { seat: StateSeat }) {
  return (
    <div className="flex min-w-0 items-center gap-2.5">
      <PersonPhoto name={seat.name} photos={seat.photos} party={seat.party ?? "O"} size={32} />
      <div className="min-w-0">
        <p className="truncate text-[13px] font-semibold leading-tight">{seat.name}</p>
        <p className="truncate text-[12px] text-ink-muted">
          {seat.party && <span className={`font-medium ${PARTY_TEXT[seat.party]}`}>{seat.party} · </span>}
          {seat.role}
        </p>
      </div>
    </div>
  );
}

function Card({ committee: c }: { committee: StateCommitteeCard }) {
  return (
    <li>
      <Link href={`/committees/${c.slug}`} className="card press flex h-full flex-col p-5 hover:bg-raised">
        <p className="text-[17px] font-semibold leading-snug">{c.name}</p>
        <p className="tabular mt-1 text-[13px] text-ink-muted">{plural(c.members, "member")}</p>
        {c.leaders.length > 0 && (
          <div className="mt-auto grid grid-cols-2 gap-3 pt-4">
            {c.leaders.map((seat) => (
              <Leader key={seat.name} seat={seat} />
            ))}
          </div>
        )}
      </Link>
    </li>
  );
}

export async function StatePicker() {
  const counts = await loadStateCommitteeCounts();
  const states = counts.sort((a, b) => STATE_NAMES[a.state].localeCompare(STATE_NAMES[b.state]));
  if (states.length === 0) return <Empty>No state committees yet.</Empty>;
  return (
    <Section title="Pick a state" aside={plural(states.reduce((sum, s) => sum + s.committees, 0), "committee")}>
      <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
        {states.map((s) => (
          <li key={s.state}>
            <Link href={`/committees?level=state&state=${s.state}`} className="card press block px-4 py-3.5 hover:bg-raised">
              <p className="truncate text-[15px] font-semibold leading-snug">{STATE_NAMES[s.state]}</p>
              <p className="tabular mt-0.5 text-[13px] text-ink-muted">{plural(s.committees, "committee")}</p>
            </Link>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export async function StateCommittees({ state }: { state: string }) {
  const [{ cards, changedOn }, counts] = await Promise.all([loadStateCommittees(state), loadStateCommitteeCounts()]);
  return (
    <>
      <div className="mt-6 flex flex-col items-start justify-between gap-3 md:flex-row md:items-center">
        <div className="space-y-3">
          {changedOn && <ListChanged state={state} changedOn={changedOn} list="committees" />}
          <StateBillsLink state={state} />
        </div>
        <StateSelect state={state} base="/committees?level=state" states={counts.map((c) => c.state)} />
      </div>
      {cards.length === 0 && (
        <div className="mt-6">
          <Empty>No committees listed for {STATE_NAMES[state]}.</Empty>
        </div>
      )}
      {CHAMBERS.map((chamber) => {
        const list = cards.filter((c) => c.chamber === chamber);
        return (
          list.length > 0 && (
            <Section key={chamber} title={stateChamber(state, chamber)} aside={plural(list.length, "committee")}>
              <ul className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                {list.map((c) => (
                  <Card key={c.slug} committee={c} />
                ))}
              </ul>
            </Section>
          )
        );
      })}
    </>
  );
}
