import Link from "next/link";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import type { Face, Latest as LatestData } from "@/lib/load-latest";
import { compactMoney, STATE_NAMES } from "@/lib/people";

export function shortDate(date: string | null) {
  if (!date) return "";
  return new Date(`${date.slice(0, 10)}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export const TRADE_KINDS: Record<string, string> = {
  purchase: "Bought",
  sale_full: "Sold",
  sale_partial: "Sold part",
  sale: "Sold",
  exchange: "Exchanged",
};

function amount(min: number | null, max: number | null) {
  if (min === null && max === null) return null;
  if (max === null) return `${compactMoney(min)}+`;
  return `${compactMoney(min)}–${compactMoney(max)}`;
}

function Card({ label, headline, detail, children }: { label: string; headline: string; detail?: string; children: React.ReactNode }) {
  return (
    <section className="card flex min-w-0 flex-col p-5">
      <p className="text-[13px] font-medium text-ink-muted">{label}</p>
      <p className="tabular mt-1 font-display text-[22px] font-semibold leading-tight tracking-tight">{headline}</p>
      {detail && <p className="tabular mt-0.5 text-[13px] text-ink-faint">{detail}</p>}
      <div className="mt-4 flex-1 space-y-3">{children}</div>
    </section>
  );
}

function Who({ face, right, sub }: { face: Face; right?: React.ReactNode; sub?: React.ReactNode }) {
  return (
    <Link href={`/people/${face.personId}`} className="press flex items-center gap-3">
      <PersonPhoto name={face.name} photos={face.photos} party={face.party} size={36} />
      <div className="min-w-0 flex-1">
        <p className="truncate text-[14px] font-semibold leading-tight">{face.name}</p>
        <p className="mt-0.5 truncate text-[12px] text-ink-muted">
          <span className={`font-medium ${PARTY_TEXT[face.party]}`}>{face.party}</span> · {sub ?? STATE_NAMES[face.state] ?? face.state}
        </p>
      </div>
      {right}
    </Link>
  );
}

function compare(now: number, usual: number) {
  if (!usual) return null;
  const change = Math.round(((now - usual) / usual) * 100);
  if (Math.abs(change) < 10) return "About usual";
  return change > 0 ? `${change}% more than a usual week` : `${Math.abs(change)}% fewer than a usual week`;
}

export function Latest({ data }: { data: LatestData }) {
  return (
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      <Card
        label="Missed more than usual"
        headline={data.spikes.length ? `${data.spikes.length} votes in two weeks` : "Attendance normal"}
        detail={data.lastVoteDay ? `Last vote ${shortDate(data.lastVoteDay)} · ${data.votesOnLastDay} roll calls that day` : undefined}
      >
        {data.spikes.length === 0 && <p className="text-[14px] text-ink-muted">No vote in the last two weeks drew twice the usual absences.</p>}
        {data.spikes.map((s) => (
          <div key={s.id} className="flex items-start gap-3">
            <div className="tabular w-12 shrink-0 text-right">
              <p className="text-[17px] font-semibold leading-none">{s.missed}</p>
              <p className="mt-1 text-[11px] text-ink-faint">usual {s.usual}</p>
            </div>
            <div className="min-w-0">
              {s.billId ? (
                <Link href={`/bills/${s.billId}`} className="line-clamp-2 text-[14px] leading-snug underline-offset-2 hover:underline">
                  {s.what}
                </Link>
              ) : (
                <p className="line-clamp-2 text-[14px] leading-snug">{s.what}</p>
              )}
              <p className="mt-0.5 text-[12px] text-ink-muted">
                {s.chamber === "senate" ? "Senate" : "House"} · {shortDate(s.date)}
              </p>
            </div>
          </div>
        ))}
      </Card>

      <Card
        label="Broke with their party"
        headline={data.breakers[0] ? `${data.breakers[0].name.split(" ").at(-1)} leads with ${data.breakers[0].breaks}` : "Party lines held"}
        detail="Votes against their party's majority, last 30 days"
      >
        {data.breakers.map((b) => (
          <Who
            key={b.personId}
            face={b}
            right={
              <span className="tabular text-right text-[13px] text-ink-muted">
                <span className="text-[15px] font-semibold text-ink">{b.breaks}</span> of {b.votes}
              </span>
            }
          />
        ))}
      </Card>

      <Card
        label="New stock trades"
        headline={`${data.trades.count.toLocaleString("en-US")} filed this week`}
        detail={compare(data.trades.count, data.trades.usual) ?? undefined}
      >
        {data.trades.top.map((t, i) => (
          <Who
            key={`${t.personId}-${i}`}
            face={t}
            sub={`${TRADE_KINDS[t.kind] ?? t.kind} ${t.ticker ?? t.asset.split(" - ")[0]}`}
            right={<span className="tabular shrink-0 text-[13px] font-medium">{amount(t.min, t.max)}</span>}
          />
        ))}
      </Card>

      <Card label="Became law" headline={data.laws[0] ? `Latest ${shortDate(data.laws[0].date)}` : "No new laws"}>
        {data.laws.map((l) => (
          <div key={l.id}>
            <Link href={`/bills/${l.id}`} className="line-clamp-2 text-[14px] leading-snug underline-offset-2 hover:underline">
              {l.title}
            </Link>
            <p className="mt-0.5 text-[12px] text-ink-muted">
              {shortDate(l.date)}
              {l.sponsor && (
                <>
                  {" · "}
                  <Link href={`/people/${l.sponsor.personId}`} className="underline decoration-line underline-offset-2 hover:decoration-ink">
                    {l.sponsor.name}
                  </Link>
                </>
              )}
            </p>
          </div>
        ))}
      </Card>

      <Card label="Coming up" headline={`${data.hearings.count} hearings this week`}>
        {data.hearings.next.map((h) => (
          <div key={h.id}>
            <p className="line-clamp-2 text-[14px] leading-snug">{h.title}</p>
            <p className="mt-0.5 truncate text-[12px] text-ink-muted">
              {new Date(h.date).toLocaleString("en-US", { weekday: "short", hour: "numeric", minute: "2-digit" })}
              {h.closed ? " · Closed" : ""}
              {h.committee ? ` · ${h.committee}` : ""}
            </p>
          </div>
        ))}
      </Card>
    </div>
  );
}
