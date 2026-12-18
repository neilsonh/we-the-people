import Link from "next/link";
import { ListChanged } from "@/components/list-changed";
import { PartyBar, PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { LevelSwitch, RegisterControls } from "@/components/register-controls";
import { StateBillsLink } from "@/components/state-bills-link";
import { loadRegister, type Breakdown } from "@/lib/load-people";
import { officeLabel, STATE_NAMES, type Level, type Party, type Person } from "@/lib/people";

export const dynamic = "force-dynamic";
export const metadata = { title: "People" };

const PAGE = 150;

type Search = Promise<Record<string, string | string[] | undefined>>;

function one(value: string | string[] | undefined) {
  return (Array.isArray(value) ? value[0] : value) ?? "";
}

function tally(rows: Breakdown[], chambers: string[]) {
  const counts: Partial<Record<Party, number>> = {};
  for (const row of rows) if (chambers.includes(row.chamber)) counts[row.party] = (counts[row.party] ?? 0) + row.people;
  return counts;
}

function Summary({ level, breakdown }: { level: Level; breakdown: Breakdown[] }) {
  const groups =
    level === "federal"
      ? [
          { label: "Senate", chambers: ["senate"] },
          { label: "House", chambers: ["house"] },
        ]
      : [
          { label: "State senates", chambers: ["upper"] },
          { label: "State houses", chambers: ["lower", "legislature"] },
          { label: "Statewide offices", chambers: ["executive"] },
        ];
  const visible = groups.filter((g) => Object.keys(tally(breakdown, g.chambers)).length > 0);
  return (
    <div className={`grid gap-6 card p-5 md:p-6 ${visible.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2"}`}>
      {visible.map((g) => (
        <PartyBar key={g.label} label={g.label} counts={tally(breakdown, g.chambers)} />
      ))}
    </div>
  );
}

function Row({ person }: { person: Person }) {
  return (
    <li>
      <Link
        href={`/people/${person.personId}`}
        className="flex items-center gap-3.5 px-4 py-2.5 transition-colors duration-150 hover:bg-fill/60 active:bg-fill"
      >
        <PersonPhoto name={person.name} photos={person.photos} party={person.party} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-[15px] font-semibold leading-tight">{person.name}</p>
          <p className="mt-0.5 truncate text-[13px] text-ink-muted">{officeLabel(person)}</p>
        </div>
        <span className={`shrink-0 text-[13px] font-medium ${PARTY_TEXT[person.party]}`}>{person.party}</span>
      </Link>
    </li>
  );
}

function grouped(people: Person[]) {
  const groups: { state: string; people: Person[] }[] = [];
  for (const person of people) {
    const last = groups.at(-1);
    if (last && last.state === person.state) last.people.push(person);
    else groups.push({ state: person.state, people: [person] });
  }
  return groups;
}

export default async function Register({ searchParams }: { searchParams: Search }) {
  const params = await searchParams;
  const level: Level = one(params.level) === "state" ? "state" : "federal";
  const party = (["D", "R", "I", "O"].includes(one(params.party)) ? one(params.party) : "") as Party | "";
  const filters = {
    level,
    state: one(params.state).toUpperCase(),
    chamber: one(params.chamber),
    party,
    query: one(params.q),
    limit: Math.min(Math.max(Number(one(params.n)) || PAGE, PAGE), 10000),
  };
  const data = await loadRegister(filters);
  const more = new URLSearchParams(Object.entries(params).flatMap(([k, v]) => (v ? [[k, one(v)]] : [])));
  more.set("n", String(filters.limit + PAGE * 2));

  return (
    <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">People</h1>
      <p className="tabular mt-1 text-[15px] text-ink-muted">
        {data.breakdown.reduce((sum, row) => sum + row.people, 0).toLocaleString("en-US")} {level === "state" ? "listed" : "in office"}
        {filters.state ? ` in ${STATE_NAMES[filters.state] ?? filters.state}` : level === "federal" ? " in Congress" : " across the states"}
      </p>

      {data.listChangedOn && (
        <div className="mt-1">
          <ListChanged state={filters.state} changedOn={data.listChangedOn} list="legislators" />
        </div>
      )}

      {level === "state" && filters.state && (
        <div className="mt-3">
          <StateBillsLink state={filters.state} />
        </div>
      )}

      <div className="mt-5">
        <LevelSwitch level={level} />
      </div>

      <div className="mt-4">
        <Summary level={level} breakdown={data.breakdown} />
      </div>

      <div className="mt-6">
        <RegisterControls
          key={`${level}`}
          level={level}
          state={filters.state}
          chamber={filters.chamber}
          party={filters.party}
          query={filters.query}
          states={data.states}
        />
      </div>

      {data.people.length === 0 ? (
        <div className="mt-16 text-center">
          <p className="text-[17px] font-semibold">No one matches</p>
          <p className="mt-1 text-[15px] text-ink-muted">Try another name, state or party.</p>
          <Link href={level === "state" ? "/people?level=state" : "/people"} className="press mt-4 inline-block rounded-full bg-fill px-4 py-2 text-[14px] font-medium">
            Clear filters
          </Link>
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          {grouped(data.people).map((group) => (
            <section key={group.state}>
              <h2 className="glass sticky top-0 z-10 -mx-4 px-8 py-2 text-[13px] font-semibold uppercase tracking-wide text-ink-muted md:top-14 md:-mx-0 md:rounded-full md:px-4">
                {STATE_NAMES[group.state] ?? group.state}
              </h2>
              <ul className="mt-1 divide-y divide-line overflow-hidden card">
                {group.people.map((person) => (
                  <Row key={`${person.personId}-${person.chamber}`} person={person} />
                ))}
              </ul>
            </section>
          ))}
          <div className="tabular flex flex-col items-center gap-3 pt-2 text-[13px] text-ink-faint">
            <span>
              Showing {data.people.length.toLocaleString("en-US")} of {data.matching.toLocaleString("en-US")}
            </span>
            {data.people.length < data.matching && (
              <Link href={`/people?${more}`} scroll={false} className="press rounded-full bg-surface px-5 py-2.5 text-[14px] font-medium text-ink">
                Show more
              </Link>
            )}
          </div>
        </div>
      )}
    </main>
  );
}
