import Link from "next/link";
import { AutoRefresh } from "@/components/auto-refresh";
import { LevelSync } from "@/components/level";
import { KindTag, Pill } from "@/components/kind-tag";
import { MeetingItem } from "@/components/meeting";
import { More } from "@/components/more";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { StateNow } from "@/components/state-now";
import { StatTile } from "@/components/stat-tile";
import { Empty, Section } from "@/components/subpage";
import type { Face } from "@/lib/face";
import { clock, moneyRange, plural, shortDate, TRADE_KINDS, weekday } from "@/lib/format";
import { kindOf, parseBillId, voteResult } from "@/lib/legislation";
import { currentLevel } from "@/lib/level";
import { loadNow, type Decision, type Filed, type Scheduled, type Week } from "@/lib/load-now";
import { billLabel, count, STATE_NAMES } from "@/lib/people";

export const dynamic = "force-dynamic";

const STALE = 12 * 60 * 60 * 1000;

function Freshness({ updated, paused }: { updated: string | null; paused: string[] }) {
  const stale = !updated || new Date().getTime() - new Date(updated).getTime() > STALE;
  return (
    <p className="tabular mt-1 text-[15px] text-ink-muted">
      <span className={stale ? "font-semibold text-ink" : undefined}>
        {updated ? `${stale ? "Out of date. Last updated" : "Updated"} ${clock(updated)}` : "Not updated yet"}
      </span>
      {paused.length > 0 && ` · Not updating: ${paused.join(", ")}`}
    </p>
  );
}

function score(yea: number | null, nay: number | null) {
  return yea === null || nay === null ? "" : ` ${yea}–${nay}`;
}

function Status({ item }: { item: Scheduled }) {
  if (!item.decided) return <Pill>No vote recorded yet</Pill>;
  const bill = parseBillId(item.billId);
  const { passed, yea, nay } = item.decided;
  return (
    <Pill tone={passed ? "strong" : "line"}>
      {voteResult(bill && kindOf(bill.type, item.officialTitle), passed)}
      {score(yea, nay)}
    </Pill>
  );
}

function Item({ href, children }: { href: string | null; children: React.ReactNode }) {
  return (
    <li>
      {href ? (
        <Link href={href} className="block px-5 py-3.5 transition-colors duration-150 hover:bg-raised">
          {children}
        </Link>
      ) : (
        <div className="px-5 py-3.5">{children}</div>
      )}
    </li>
  );
}

function ScheduledItem({ item }: { item: Scheduled }) {
  const bill = parseBillId(item.billId);
  return (
    <Item href={item.inDatabase ? `/bills/${item.billId}` : null}>
      <div className="flex flex-col-reverse items-start justify-between gap-x-3 gap-y-1.5 md:flex-row">
        <p className="line-clamp-2 text-[15px] font-medium leading-snug">{item.title}</p>
        <span className="shrink-0">
          <Status item={item} />
        </span>
      </div>
      <p className="tabular mt-1 text-[12px] text-ink-muted">
        {bill ? billLabel(bill.type, bill.number) : item.label}
        {bill && (
          <>
            {" · "}
            <KindTag type={bill.type} title={item.officialTitle} />
          </>
        )}
        {item.decided && ` · ${shortDate(item.decided.date)}`}
        {item.decided?.neededTwoThirds && " · needed two-thirds"}
      </p>
    </Item>
  );
}

function Group({ title, note, items, shown }: { title: string; note: string; items: Scheduled[]; shown: number }) {
  if (items.length === 0) return null;
  const rest = items.slice(shown);
  return (
    <div className="card overflow-hidden">
      <div className="border-b border-line px-5 py-3.5">
        <p className="text-[15px] font-semibold">
          {title} <span className="tabular font-normal text-ink-faint">{items.length}</span>
        </p>
        <p className="text-[13px] text-ink-muted">{note}</p>
      </div>
      <ul className="divide-y divide-line">
        {items.slice(0, shown).map((i) => (
          <ScheduledItem key={i.id} item={i} />
        ))}
      </ul>
      {rest.length > 0 && (
        <More label={`Show ${rest.length} more`}>
          {rest.map((i) => (
            <ScheduledItem key={i.id} item={i} />
          ))}
        </More>
      )}
    </div>
  );
}

function openFirst(items: Scheduled[]) {
  return [...items].sort((a, b) => Number(Boolean(a.decided)) - Number(Boolean(b.decided)) || (b.decided?.date ?? "").localeCompare(a.decided?.date ?? ""));
}

function WeekList({ week }: { week: Week }) {
  const items = openFirst(week.items);
  return (
    <div className="space-y-3">
      <Group title="Regular votes" note="Need a majority to pass" items={items.filter((i) => i.fullDebate)} shown={8} />
      <Group title="Fast-track votes" note="Short debate, no amendments, and two-thirds needed to pass" items={items.filter((i) => !i.fullDebate)} shown={8} />
    </div>
  );
}

function DecisionItem({ decision: d }: { decision: Decision }) {
  const bill = parseBillId(d.billId);
  const result = d.nomination ? (d.passed ? "Confirmed" : "Rejected") : voteResult(bill && kindOf(bill.type, d.officialTitle), d.passed);
  return (
    <Item href={d.inDatabase ? `/bills/${d.billId}` : null}>
      <div className="flex flex-col-reverse items-start justify-between gap-x-3 gap-y-1.5 md:flex-row">
        <p className="line-clamp-2 text-[15px] font-medium leading-snug">{d.title}</p>
        <span className="shrink-0">
          <Pill tone={d.passed ? "strong" : "line"}>
            {result}
            {score(d.yea, d.nay)}
          </Pill>
        </span>
      </div>
      <p className="tabular mt-1 text-[12px] text-ink-muted">
        {d.chamber === "senate" ? "Senate" : "House"} · {shortDate(d.date)} ·{" "}
        {d.nomination && <span className="font-semibold text-ink">Nomination</span>}
        {!d.nomination && bill && <KindTag type={bill.type} title={d.officialTitle} />}
        {d.how && ` · ${d.how}`}
        {d.neededTwoThirds && " · needed two-thirds"}
      </p>
    </Item>
  );
}

function Who({ face, sub, right }: { face: Face; sub: React.ReactNode; right?: React.ReactNode }) {
  return (
    <>
      <PersonPhoto name={face.name} photos={face.photos} party={face.party} size={40} />
      <div className="min-w-0 flex-1">
        <p className="truncate text-[15px] font-semibold leading-tight">{face.name}</p>
        <p className="mt-0.5 truncate text-[12px] text-ink-muted">
          <span className={`font-medium ${PARTY_TEXT[face.party]}`}>{face.party}</span> · {sub}
        </p>
      </div>
      {right}
    </>
  );
}

function FiledItem({ filing: f }: { filing: Filed }) {
  const top = [...new Set(f.top.map((t) => `${TRADE_KINDS[t.kind] ?? t.kind} ${t.name}`))].slice(0, 3);
  return (
    <li>
      <Link href={`/people/${f.personId}/trades`} className="block px-5 py-3.5 transition-colors duration-150 hover:bg-raised">
        <div className="flex items-center gap-3">
          <Who
            face={f}
            sub={`Filed ${shortDate(f.filed)}`}
            right={
              <div className="tabular shrink-0 text-right">
                <p className="text-[15px] font-semibold">{plural(f.trades, "trade")}</p>
                <p className="text-[12px] text-ink-muted">{moneyRange(f.min, f.max)}</p>
              </div>
            }
          />
        </div>
        <p className="tabular mt-2 line-clamp-2 text-[13px] leading-snug text-ink-muted">
          {top.join(", ")}
          {f.trades > top.length ? " and more" : ""}
          {f.days !== null ? ` · ${f.trades > 1 ? "typically reported" : "reported"} ${f.days > 0 ? `${plural(f.days, "day")} after trading` : "the same day"}` : ""}
        </p>
      </Link>
    </li>
  );
}

function usual(now: number, typical: number) {
  if (!typical) return undefined;
  const change = Math.round(((now - typical) / typical) * 100);
  if (Math.abs(change) < 10) return "About a usual week";
  return change > 100 ? `${(now / typical).toFixed(1)}× a usual week` : `${Math.abs(change)}% ${change > 0 ? "more" : "fewer"} than a usual week`;
}

export default async function NowPage({ searchParams }: { searchParams: Promise<{ state?: string }> }) {
  const { state } = await searchParams;
  if ((await currentLevel()) === "state")
    return (
      <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
        <LevelSync level="state" />
        <StateNow state={state && Object.hasOwn(STATE_NAMES, state.toUpperCase()) ? state.toUpperCase() : ""} />
      </main>
    );
  const now = await loadNow();
  const scheduled = now.weeks.flatMap((w) => w.items);
  const open = scheduled.filter((i) => !i.decided).length;
  const lastDay = now.decisions[0]?.date ?? null;
  const passed = now.decisions.filter((d) => d.passed).length;
  return (
    <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
      <LevelSync level="federal" />
      <AutoRefresh />
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">Right now in Congress</h1>
      <Freshness updated={now.updated} paused={now.paused} />

      <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Up for a House vote" href="#votes" value={count(open)} detail={scheduled.length ? `Of ${scheduled.length} on the list` : "No list posted"} />
        <StatTile label="Decided in the past week" href="#decided" value={count(now.decisions.length)} detail={`${passed} passed, ${now.decisions.length - passed} failed`} />
        <StatTile label="Trades filed in the past week" href="#trades" value={count(now.trades.week)} detail={usual(now.trades.week, now.trades.usual)} />
        <StatTile label="New laws this Congress" href="#laws" value={count(now.laws.total)} detail={now.laws.latest[0] ? `Latest ${shortDate(now.laws.latest[0].date)}` : null} />
      </div>

      <div className="grid gap-x-8 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <div className="min-w-0">
          <div id="votes" className="scroll-mt-16">
            {now.weeks.length === 0 ? (
              <Section title="Up for a vote">
                <Empty>The House has not posted a list for this week. It posts one before each week it plans to vote.</Empty>
              </Section>
            ) : (
              now.weeks.map((w, i) => (
                <Section key={w.week} title={i === 0 ? "Up for a vote in the House" : "Up next"} aside={`Week of ${shortDate(w.week)}`}>
                  <WeekList week={w} />
                </Section>
              ))
            )}
            <p className="mt-3 text-[13px] leading-relaxed text-ink-faint">
              The House’s own list of what may come up. Some of it won’t get a vote. Votes taken without a roll call show up a day or two later.
            </p>
          </div>

          <Section title="In the Senate">
            <div className="card px-5 py-4 text-[15px] leading-relaxed">
              {now.senate.next && new Date(now.senate.next) > new Date() ? (
                <p>
                  Meets next <span className="font-semibold">{clock(now.senate.next)}</span>
                  {now.senate.proForma ? ", with no votes planned" : ""}.
                </p>
              ) : (
                now.senate.next && (
                  <p>
                    {new Date(now.senate.next).toDateString() === new Date().toDateString() ? "Meeting today, starting " : "Last scheduled to meet "}
                    <span className="font-semibold">{clock(now.senate.next)}</span>.
                  </p>
                )
              )}
              <p className="text-ink-muted">
                {plural(now.senate.nominations, "nomination")} waiting for a vote.
              </p>
            </div>
          </Section>

          <div id="decided" className="scroll-mt-16">
            <Section title="Just decided" aside={lastDay ? `Latest ${weekday(lastDay)}` : undefined}>
              {now.decisions.length === 0 ? (
                <Empty>No bills or nominations decided in the past week.</Empty>
              ) : (
                <div className="card overflow-hidden">
                  <ul className="divide-y divide-line">
                    {now.decisions.slice(0, 10).map((d) => (
                      <DecisionItem key={d.id} decision={d} />
                    ))}
                  </ul>
                  {now.decisions.length > 10 && (
                    <More label={`Show ${now.decisions.length - 10} more`}>
                      {now.decisions.slice(10).map((d) => (
                        <DecisionItem key={d.id} decision={d} />
                      ))}
                    </More>
                  )}
                </div>
              )}
            </Section>
          </div>
        </div>

        <div className="min-w-0">
          <div id="trades" className="scroll-mt-16">
            <Section title="Newly filed trades" aside={now.trades.people ? `${plural(now.trades.people, "member")} in the past week` : undefined}>
              {now.trades.filed.length === 0 ? (
                <Empty>No trades filed in the past three weeks.</Empty>
              ) : (
                <ul className="card divide-y divide-line overflow-hidden">
                  {now.trades.filed.map((f) => (
                    <FiledItem key={`${f.personId}-${f.filed}`} filing={f} />
                  ))}
                </ul>
              )}
              <p className="mt-3 text-[13px] leading-relaxed text-ink-faint">Members have up to 45 days to report a trade. Includes trades by spouses and children.</p>
            </Section>
          </div>

          <Section title="Coming up in committee">
            {now.meetings.length === 0 ? (
              <Empty>No meetings scheduled in the next two weeks.</Empty>
            ) : (
              <ul className="card divide-y divide-line overflow-hidden">
                {now.meetings.map((m) => (
                  <MeetingItem key={m.id} meeting={m} />
                ))}
              </ul>
            )}
          </Section>

          <div id="laws" className="scroll-mt-16">
            <Section title="New laws">
              <ul className="card divide-y divide-line overflow-hidden">
                {now.laws.latest.map((l) => (
                  <Item key={l.id} href={`/bills/${l.id}`}>
                    <p className="line-clamp-2 text-[15px] font-medium leading-snug">{l.title}</p>
                    <p className="mt-0.5 text-[12px] text-ink-muted">Became law {shortDate(l.date)}</p>
                  </Item>
                ))}
              </ul>
            </Section>
          </div>

          {now.breaks.length > 0 && (
            <Section title="Breaking with their party" aside="Last 30 days">
              <ul className="card divide-y divide-line overflow-hidden">
                {now.breaks.map((b) => (
                  <li key={b.personId}>
                    <Link href={`/people/${b.personId}/votes?show=broke`} className="flex items-center gap-3 px-5 py-3 transition-colors duration-150 hover:bg-raised">
                      <Who
                        face={b}
                        sub={STATE_NAMES[b.state] ?? b.state}
                        right={
                          <span className="tabular shrink-0 text-[13px] text-ink-muted">
                            <span className="text-[15px] font-semibold text-ink">{b.breaks}</span> of {b.votes} votes
                          </span>
                        }
                      />
                    </Link>
                  </li>
                ))}
              </ul>
            </Section>
          )}

          {now.absences.length > 0 && (
            <Section title="Unusually high absences" aside="Last two weeks">
              <ul className="card divide-y divide-line overflow-hidden">
                {now.absences.map((a) => (
                  <Item key={a.id} href={a.billId ? `/bills/${a.billId}` : null}>
                    <p className="line-clamp-2 text-[15px] font-medium leading-snug">{a.what}</p>
                    <p className="tabular mt-0.5 text-[12px] text-ink-muted">
                      {a.chamber === "senate" ? "Senate" : "House"} · {shortDate(a.date)} · {a.missed} absent, usually {a.usual}
                    </p>
                  </Item>
                ))}
              </ul>
            </Section>
          )}
        </div>
      </div>
    </main>
  );
}
