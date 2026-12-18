import { LevelSync } from "@/components/level";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { PARTY_TEXT } from "@/components/party-bar";
import { Pill } from "@/components/kind-tag";
import { ListChanged } from "@/components/list-changed";
import { PersonPhoto } from "@/components/person-photo";
import { SeatMap } from "@/components/seat-map";
import { StatTile } from "@/components/stat-tile";
import { loadSeatShape, loadStateSeatShape } from "@/lib/load-shape";
import { committeeName, committeeRole } from "@/lib/committees";
import { loadStateRecord } from "@/lib/load-state-bills";
import { loadStateSeats, type StateSeatOn } from "@/lib/load-state-committees";
import { loadCommittees, type Committee } from "@/lib/load-member";
import { loadPerson, type FederalDetail, type StateDetail } from "@/lib/load-people";
import { compactMoney, count, officeLabel, ordinal, percent, stateChamber, yearsSince, type Person } from "@/lib/people";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const page = await loadPerson((await params).id);
  return { title: page?.person.name ?? "Not found" };
}

function median(value: number | null, digits = 1, suffix = "%") {
  return value === null ? null : `Chamber median ${value.toFixed(digits)}${suffix}`;
}

function year(date: string | null) {
  return date ? date.slice(0, 4) : null;
}

function longDate(date: string | null) {
  if (!date) return null;
  return new Date(`${date}T00:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-10">
      <h2 className="font-display text-[22px] font-semibold tracking-tight">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Tenure({ person, federal }: { person: Person; federal: FederalDetail | null }) {
  if (!federal) return null;
  const since = federal.inChamberSince;
  const years = yearsSince(since);
  const parts = [
    since ? `In the ${person.chamber === "senate" ? "Senate" : "House"} since ${year(since)}` : null,
    years !== null ? `${years} ${years === 1 ? "year" : "years"}` : null,
    federal.nextElection ? `Up for election ${federal.nextElection}` : null,
  ].filter(Boolean);
  return <p className="tabular mt-2 text-[15px] text-ink-muted">{parts.join(" · ")}</p>;
}

const PARTY_MEMBER: Record<string, string> = { R: "Republican", D: "Democrat", I: "independent", O: "member" };

function Committees({ committees, person }: { committees: Committee[]; person: Person }) {
  if (committees.length === 0) return null;
  const chamber = person.chamber === "senate" ? "Senate" : "House";
  return (
    <Section title="Committees">
      <p className="-mt-2 mb-4 max-w-2xl text-[15px] leading-relaxed text-ink-muted">
        Committees are small groups that write and review bills in one area before the full {chamber} votes. Subcommittees each take
        one slice of a committee&rsquo;s work.
      </p>
      <ul className="card divide-y divide-line overflow-hidden">
        {committees.map((c) => {
          const subs = [...c.subcommittees].sort((a, b) => Number(Boolean(b.title)) - Number(Boolean(a.title)) || a.name.localeCompare(b.name));
          return (
            <li key={c.id} className="px-5 py-4">
              <div className="flex items-start justify-between gap-3">
                <Link href={`/committees/${c.id}`} className="text-[17px] font-semibold leading-snug underline-offset-4 hover:underline">
                  {committeeName(c.name)}
                </Link>
                <span
                  className={`shrink-0 rounded-full px-2.5 py-0.5 text-[12px] font-semibold ${committeeRole(c.title) ? "bg-ink text-bg" : "border border-ink text-ink"}`}
                >
                  {committeeRole(c.title) ?? "Member"}
                </span>
              </div>
              {c.rank && (
                <p className="tabular mt-1 text-[13px] text-ink-muted">
                  {c.rank === 1 ? "Most" : `${ordinal(c.rank)} most`} senior {PARTY_MEMBER[person.party]} on the committee
                </p>
              )}
              {subs.length > 0 && (
                <div className="mt-3">
                  <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-faint">Subcommittees</p>
                  <ul className="mt-1.5 space-y-1">
                    {subs.map((sub) => (
                      <li key={sub.id} className="flex items-baseline justify-between gap-3 text-[14px]">
                        <Link href={`/committees/${sub.id}`} className={`underline-offset-2 hover:underline ${sub.title ? "font-medium text-ink" : "text-ink-muted"}`}>
                          {sub.name}
                        </Link>
                        {committeeRole(sub.title) && <span className="shrink-0 text-[13px] font-semibold">{committeeRole(sub.title)}</span>}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </Section>
  );
}

function FederalRecord({ federal, chamber, base, committees, person }: { federal: FederalDetail; chamber: string; base: string; committees: Committee[]; person: Person }) {
  const tradeRange =
    federal.tradeMin !== null && federal.tradeMax !== null
      ? `${compactMoney(federal.tradeMin)}–${compactMoney(federal.tradeMax)} traded`
      : null;
  const worth =
    federal.netLow !== null && federal.netHigh !== null ? `${compactMoney(federal.netLow)}–${compactMoney(federal.netHigh)}` : null;
  return (
    <>
      <Committees committees={committees} person={person} />

      <Section title="Voting">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <StatTile
            label="Votes missed"
            value={percent(federal.missedPct.value)}
            detail={median(federal.missedPct.median)}
            meter={federal.missedPct.value !== null ? { value: federal.missedPct.value, median: federal.missedPct.median, max: 20 } : undefined}
            href={`${base}/votes?show=missed`}
          />
          <StatTile
            label="Votes with party"
            value={percent(federal.withPartyPct.value)}
            detail={median(federal.withPartyPct.median)}
            meter={federal.withPartyPct.value !== null ? { value: federal.withPartyPct.value, median: federal.withPartyPct.median } : undefined}
            href={`${base}/votes?show=broke`}
          />
          <StatTile label="Roll calls" href={`${base}/votes`} value={count(federal.rollCalls)} detail={`This Congress, ${chamber === "senate" ? "Senate" : "House"}`} />
          <StatTile label="Bipartisan bills" href={`${base}/bills`} value={percent(federal.bipartisanPct, 0)} detail="Of bills sponsored, with a cosponsor from the other party" />
        </div>
      </Section>

      <Section title="Bills">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <StatTile
            label="Sponsored"
            href={`${base}/bills`}
            value={count(federal.sponsored.value)}
            detail={median(federal.sponsored.median, 0, "")}
          />
          <StatTile label="Became law" href={`${base}/bills?show=law`} value={count(federal.becameLaw)} />
        </div>
      </Section>

      <Section title="Money">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <StatTile
            label={federal.cycle ? `Raised for ${federal.cycle}` : "Raised"}
            href={`${base}/campaign`}
            value={compactMoney(federal.raised)}
            detail={federal.fromIndividuals !== null ? `${compactMoney(federal.fromIndividuals)} from individuals, ${compactMoney(federal.fromPacs)} from PACs` : null}
          />
          <StatTile label="Cash on hand" href={`${base}/campaign`} value={compactMoney(federal.cashOnHand)} />
          <StatTile label={federal.netYear ? `Net worth, ${federal.netYear}` : "Net worth"} href={`${base}/net-worth`} value={worth} detail={worth ? "Range from their annual disclosure" : "No annual disclosure read yet"} />
          <StatTile
            label="Stock trades"
            href={`${base}/trades`}
            value={count(federal.trades ?? 0)}
            detail={federal.trades ? [tradeRange, federal.lastTrade ? `latest ${longDate(federal.lastTrade)}` : null].filter(Boolean).join(", ") : "None reported"}
          />
        </div>
      </Section>

      {federal.census && (
        <Section title={chamber === "senate" ? "The state" : "The district"}>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
            <StatTile label="People" value={count(federal.census.population)} />
            <StatTile label="Median household income" value={compactMoney(federal.census.income)} />
            <StatTile label="Median age" value={federal.census.age !== null ? federal.census.age.toFixed(1) : null} />
            <StatTile label="Bachelor's degree or higher" value={percent(federal.census.degree)} detail="Adults 25 and over" />
            <StatTile label="Below the poverty line" value={percent(federal.census.poverty)} />
            <StatTile label="No health insurance" value={percent(federal.census.uninsured)} />
          </div>
          <p className="mt-3 text-[13px] text-ink-faint">Census American Community Survey, 5-year estimates.</p>
        </Section>
      )}

      <Contact
        rows={[
          ["Website", federal.website, federal.website],
          ["Phone", federal.phone, federal.phone ? `tel:${federal.phone}` : null],
          ["Office", federal.office, null],
        ]}
      />
    </>
  );
}

function Contact({ rows }: { rows: [string, string | null, string | null][] }) {
  const shown = rows.filter(([, value]) => value);
  if (shown.length === 0) return null;
  return (
    <Section title="Contact">
      <dl className="divide-y divide-line overflow-hidden card">
        {shown.map(([label, value, href]) => (
          <div key={label} className="flex gap-4 px-5 py-3.5 text-[15px]">
            <dt className="w-24 shrink-0 text-ink-muted">{label}</dt>
            <dd className="min-w-0 flex-1 break-words">
              {href ? (
                <a href={href} className="text-ink underline decoration-line underline-offset-4 hover:decoration-ink">
                  {value!.replace(/^https?:\/\//, "").replace(/\/$/, "")}
                </a>
              ) : (
                value
              )}
            </dd>
          </div>
        ))}
      </dl>
    </Section>
  );
}

const LINK_NAMES: Record<string, string> = {
  ballotpedia: "Ballotpedia",
  wikipedia: "Wikipedia",
  votesmart: "Vote Smart",
  website: "Website",
  twitter: "X",
  facebook: "Facebook",
  instagram: "Instagram",
  youtube: "YouTube",
};

function linkHref(kind: string, value: string) {
  if (kind === "ballotpedia") return `https://ballotpedia.org/${encodeURIComponent(value.replaceAll(" ", "_"))}`;
  if (kind === "wikipedia") return `https://en.wikipedia.org/wiki/${encodeURIComponent(value.replaceAll(" ", "_"))}`;
  if (kind === "votesmart") return `https://justfacts.votesmart.org/candidate/${encodeURIComponent(value)}`;
  if (kind === "twitter") return `https://x.com/${encodeURIComponent(value)}`;
  if (kind === "facebook") return `https://www.facebook.com/${encodeURIComponent(value)}`;
  if (kind === "instagram") return `https://www.instagram.com/${encodeURIComponent(value)}`;
  if (kind === "youtube") return `https://www.youtube.com/${encodeURIComponent(value)}`;
  return /^https?:\/\//.test(value) ? value : null;
}

function StateCommittees({ seats, home }: { seats: StateSeatOn[]; home: string }) {
  if (seats.length === 0) return null;
  return (
    <Section title="Committees">
      <ul className="card divide-y divide-line overflow-hidden">
        {seats.map((s) => (
          <li key={s.slug}>
            <Link href={`/committees/${s.slug}`} className="flex items-center justify-between gap-3 px-5 py-3.5 transition-colors duration-150 hover:bg-raised">
              <div className="min-w-0">
                <p className="text-[15px] font-semibold leading-snug">{s.name}</p>
                <p className="mt-0.5 text-[12px] text-ink-muted">{stateChamber(home, s.chamber)}</p>
              </div>
              <Pill tone={s.role ? "strong" : "line"}>{s.role ?? "Member"}</Pill>
            </Link>
          </li>
        ))}
      </ul>
    </Section>
  );
}

function StateRecord({
  state,
  home,
  seats,
  record,
  base,
}: {
  state: StateDetail;
  home: string;
  seats: StateSeatOn[];
  record: { bills: number; primary: number; votes: number };
  base: string;
}) {
  const websites = state.links.filter((l) => l.kind === "website").slice(0, 1);
  const others = state.links.filter((l) => l.kind !== "website" && LINK_NAMES[l.kind]);
  const seen = new Set<string>();
  const links = [...websites, ...others].filter((l) => !seen.has(l.kind) && seen.add(l.kind));
  return (
    <>
      {record.bills + record.votes > 0 && (
        <Section title="In the legislature">
          <div className="grid grid-cols-2 gap-3">
            <StatTile
              label="Bills and resolutions"
              value={count(record.bills)}
              detail={`${count(record.primary)} as lead sponsor`}
              href={record.bills ? `${base}/bills` : undefined}
            />
            <StatTile label="Recorded votes" value={count(record.votes)} href={record.votes ? `${base}/votes` : undefined} />
          </div>
        </Section>
      )}
      <StateCommittees seats={seats} home={home} />
      <Contact
        rows={[
          ["Email", state.email, state.email ? `mailto:${state.email}` : null],
          ["Capitol", state.capitolPhone, state.capitolPhone ? `tel:${state.capitolPhone}` : null],
          ["District", state.districtPhone, state.districtPhone ? `tel:${state.districtPhone}` : null],
          ["Address", state.districtAddress ?? state.capitolAddress, null],
        ]}
      />
      {links.length > 0 && (
        <Section title="Elsewhere">
          <div className="flex flex-wrap gap-2">
            {links.map((l) => {
              const href = linkHref(l.kind, l.value);
              return href ? (
                <a key={l.kind} href={href} className="press rounded-full bg-surface px-4 py-2 text-[14px] font-medium">
                  {LINK_NAMES[l.kind]}
                </a>
              ) : null;
            })}
          </div>
        </Section>
      )}
      {state.listChangedOn && (
        <div className="mt-10">
          <ListChanged state={home} changedOn={state.listChangedOn} list="legislators" />
        </div>
      )}
    </>
  );
}

export default async function PersonPage({ params }: { params: Params }) {
  const page = await loadPerson((await params).id);
  if (!page) notFound();
  const { person, offices, federal, state } = page;
  const seatDistrict = person.chamber === "house" ? Number(person.district ?? 0) : null;
  const [committees, stateSeats, stateRecord, shape] = await Promise.all([
    federal ? loadCommittees(federal.bioguideId) : [],
    state ? loadStateSeats(person.personId) : [],
    state ? loadStateRecord(person.personId) : { bills: 0, primary: 0, votes: 0 },
    (person.level === "federal" ? loadSeatShape(person.state, seatDistrict) : loadStateSeatShape(person.personId)).catch(() => null),
  ]);
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <LevelSync level={person.level} />
      <Link href="/people" className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink">
        <span aria-hidden className="text-[20px] leading-none">‹</span> People
      </Link>

      <header className="mt-6 flex flex-col items-start gap-5 md:flex-row md:items-center md:gap-7">
        <PersonPhoto name={person.name} photos={person.photos} party={person.party} size={112} ring />
        <div className="min-w-0">
          <h1 className="font-display text-[32px] font-bold leading-tight tracking-tight md:text-[40px]">{person.name}</h1>
          <p className="mt-1 text-[17px]">
            <span className={`font-semibold ${PARTY_TEXT[person.party]}`}>{person.partyName}</span>
            <span className="text-ink-muted"> · {officeLabel(person)}</span>
          </p>
          <Tenure person={person} federal={federal} />
        </div>
        {shape && (
          <div className="h-44 w-full md:ml-auto md:h-40 md:w-56 md:shrink-0">
            <SeatMap shape={shape} party={person.party} label={officeLabel(person)} />
          </div>
        )}
      </header>

      {offices.length > 1 && (
        <div className="mt-6 card px-5 py-4 text-[15px]">
          <p className="text-[13px] font-medium text-ink-muted">Also listed as</p>
          {offices.slice(1).map((o) => (
            <p key={`${o.level}-${o.chamber}`} className="mt-1">
              {officeLabel(o)}
            </p>
          ))}
        </div>
      )}

      {federal && <FederalRecord federal={federal} chamber={person.chamber} base={`/people/${person.personId}`} committees={committees} person={person} />}
      {state && <StateRecord state={state} home={person.state} seats={stateSeats} record={stateRecord} base={`/people/${person.personId}`} />}
    </main>
  );
}
