import Link from "next/link";
import { AutoRefresh } from "@/components/auto-refresh";
import { LevelSync } from "@/components/level";
import { KindTag, Pill } from "@/components/kind-tag";
import { More } from "@/components/more";
import { RuleItem } from "@/components/rule";
import { StateNow } from "@/components/state-now";
import { StatTile } from "@/components/stat-tile";
import { Empty, Section } from "@/components/subpage";
import { clock, plural, shortDate, weekday } from "@/lib/format";
import { kindOf, parseBillId, voteResult } from "@/lib/legislation";
import { currentLevel } from "@/lib/level";
import { loadRuleCounts } from "@/lib/load-rules";
import { loadNow, type Passed } from "@/lib/load-now";
import { count, STATE_NAMES } from "@/lib/people";
import { dcToday } from "@/lib/rules";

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

function PassedItem({ item: p }: { item: Passed }) {
  const bill = parseBillId(p.billId);
  const kind = bill && kindOf(bill.type, p.officialTitle);
  const body = (
    <>
      <div className="flex flex-col-reverse items-start justify-between gap-x-3 gap-y-1.5 md:flex-row">
        <p className="line-clamp-2 text-[15px] font-medium leading-snug">{p.title}</p>
        <span className="shrink-0">
          {p.law ? (
            <Pill tone="strong">Became law</Pill>
          ) : (
            <Pill tone="line">
              {voteResult(kind, true)}
              {p.yea === null || p.nay === null ? "" : ` ${p.yea}–${p.nay}`}
            </Pill>
          )}
        </span>
      </div>
      <p className="tabular mt-1 text-[12px] text-ink-muted">
        {p.law ? "Signed into law" : p.chamber === "senate" ? "Senate" : "House"} · {shortDate(p.date)}
        {bill && (
          <>
            {" · "}
            <KindTag type={bill.type} title={p.officialTitle} />
          </>
        )}
        {p.how && ` · ${p.how}`}
      </p>
    </>
  );
  return (
    <li>
      {p.inDatabase ? (
        <Link href={`/bills/${p.billId}`} className="block px-5 py-3.5 transition-colors duration-150 hover:bg-raised">
          {body}
        </Link>
      ) : (
        <div className="px-5 py-3.5">{body}</div>
      )}
    </li>
  );
}

const SHOWN = 12;

export default async function NowPage({ searchParams }: { searchParams: Promise<{ state?: string }> }) {
  const { state } = await searchParams;
  if ((await currentLevel()) === "state")
    return (
      <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
        <LevelSync level="state" />
        <StateNow state={state && Object.hasOwn(STATE_NAMES, state.toUpperCase()) ? state.toUpperCase() : ""} />
      </main>
    );
  const today = dcToday();
  const [now, rules] = await Promise.all([loadNow(), loadRuleCounts(today)]);
  const votes = now.passed.filter((p) => !p.law);
  const house = votes.filter((p) => p.chamber === "house").length;
  const lastDay = now.passed[0]?.date ?? null;
  return (
    <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
      <LevelSync level="federal" />
      <AutoRefresh />
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">Right now in Washington</h1>
      <Freshness updated={now.updated} paused={now.paused} />

      <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Passed in the past week" href="#passed" value={count(votes.length)} detail={`${house} in the House, ${votes.length - house} in the Senate`} />
        <StatTile label="New laws this Congress" value={count(now.laws.total)} detail={now.laws.latest ? `Latest ${shortDate(now.laws.latest)}` : null} />
        <StatTile label="Rules open for comment" href="/rules" value={count(rules.open)} detail={`${rules.closingSoon} closing within a week`} />
        <StatTile label="Final rules in the past week" href="/rules?show=final" value={count(rules.finalWeek)} detail={`${plural(rules.ordersYear, "executive order")} this year`} />
      </div>

      <div className="grid gap-x-8 lg:grid-cols-2">
        <div id="passed" className="min-w-0 scroll-mt-16">
          <Section title="Just passed" aside={lastDay ? `Latest ${weekday(lastDay)}` : undefined}>
            {now.passed.length === 0 ? (
              <Empty>Nothing has passed the House or Senate in the past week.</Empty>
            ) : (
              <div className="card overflow-hidden">
                <ul className="divide-y divide-line">
                  {now.passed.slice(0, SHOWN).map((p) => (
                    <PassedItem key={p.id} item={p} />
                  ))}
                </ul>
                {now.passed.length > SHOWN && (
                  <More label={`Show ${now.passed.length - SHOWN} more`}>
                    {now.passed.slice(SHOWN).map((p) => (
                      <PassedItem key={p.id} item={p} />
                    ))}
                  </More>
                )}
              </div>
            )}
            <p className="mt-3 text-[13px] leading-relaxed text-ink-faint">
              Votes with a recorded count show up within the hour. Votes taken by voice show up a day or two later.
            </p>
          </Section>
        </div>

        <div className="min-w-0">
          <Section title="New rules and orders" aside={now.rules.latest ? `Latest ${weekday(now.rules.latest)}` : undefined}>
            {now.rules.rows.length === 0 ? (
              <Empty>No orders from the President or flagged rules in the past two weeks.</Empty>
            ) : (
              <div className="card overflow-hidden">
                <ul className="divide-y divide-line">
                  {now.rules.rows.map((r) => (
                    <RuleItem key={r.id} rule={r} today={today} />
                  ))}
                </ul>
                <Link href="/rules" className="block border-t border-line px-5 py-3.5 text-[14px] font-semibold transition-colors duration-150 hover:bg-raised">
                  All rules and orders
                </Link>
              </div>
            )}
            <p className="mt-3 text-[13px] leading-relaxed text-ink-faint">
              The President’s documents, and the agency rules the White House flagged as significant. Agencies published {plural(now.rules.week, "document")} in the past week.
            </p>
          </Section>
        </div>
      </div>
    </main>
  );
}
