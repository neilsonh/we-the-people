import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { BillRows, QuarterBars, Row, money } from "@/components/lobbying";
import { StatTile } from "@/components/stat-tile";
import { Section } from "@/components/subpage";
import { quarterLabel } from "@/lib/lobbying";
import { loadClient } from "@/lib/load-lobbying";
import { compactMoney, count } from "@/lib/people";

export const dynamic = "force-dynamic";

type Params = Promise<{ name: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  return { title: decodeURIComponent((await params).name) };
}

export default async function ClientPage({ params }: { params: Params }) {
  const client = await loadClient(decodeURIComponent((await params).name));
  if (!client) notFound();
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <Link href="/lobbying" className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink">
        <span aria-hidden className="text-[20px] leading-none">‹</span> Lobbying
      </Link>
      <header className="mt-5">
        <h1 className="font-display text-[28px] font-bold leading-tight tracking-tight md:text-[36px]">{client.name}</h1>
        {(client.description || client.state) && (
          <p className="mt-2 text-[15px] text-ink-muted">{[client.description, client.state].filter(Boolean).join(" · ")}</p>
        )}
        <p className="mt-3 text-[13px] text-ink-faint">Shown exactly as filed. Other spellings of this name appear as separate organizations.</p>
      </header>

      <div className="mt-8 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Reported spending" value={compactMoney(client.total)} />
        <StatTile label="Filers" value={count(client.firms.length)} detail="Firms or their own staff" />
        <StatTile label="Bills named" value={count(client.billCount)} />
        <StatTile label="Quarters" value={count(client.quarters.length)} />
      </div>

      <Section title="By quarter">
        <QuarterBars quarters={client.quarters} />
      </Section>

      <Section title="Who lobbied for them">
        <ul className="card divide-y divide-line overflow-hidden">
          {client.firms.map((f) => (
            <Row
              key={f.id}
              title={f.inHouse ? `${f.name} (own staff)` : f.name}
              detail={`${f.count} ${f.count === 1 ? "report" : "reports"}`}
              value={money(f.amount)}
            />
          ))}
        </ul>
      </Section>

      {client.bills.length > 0 && (
        <Section title="Bills they named" aside={client.billCount > client.bills.length ? `Top ${client.bills.length} of ${client.billCount}` : `${client.billCount}`}>
          <BillRows bills={client.bills} unit={["report", "reports"]} />
        </Section>
      )}

      {client.issues.length > 0 && (
        <Section title="Issues">
          <div className="flex flex-wrap gap-2">
            {client.issues.map((i) => (
              <span key={i.issue} className="rounded-full bg-fill px-3 py-1.5 text-[14px]">
                {i.issue} <span className="tabular text-ink-muted">{i.count}</span>
              </span>
            ))}
          </div>
        </Section>
      )}

      {client.contacted.length > 0 && (
        <Section title="Who they contacted">
          <ul className="card divide-y divide-line overflow-hidden">
            {client.contacted.map((c) => (
              <Row key={c.name} title={c.name} value={`${c.count} ${c.count === 1 ? "report" : "reports"}`} />
            ))}
          </ul>
        </Section>
      )}

      {client.lobbyists.length > 0 && (
        <Section title="Lobbyists" aside={client.lobbyistCount > client.lobbyists.length ? `${client.lobbyists.length} of ${client.lobbyistCount}` : `${client.lobbyistCount}`}>
          <ul className="card divide-y divide-line overflow-hidden">
            {client.lobbyists.map((l) => (
              <li key={l.name} className="px-5 py-3">
                <p className="text-[15px] font-medium">{l.name}</p>
                {l.position && <p className="mt-0.5 text-[13px] leading-snug text-ink-muted">Formerly: {l.position}</p>}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section title="Every report" aside={`${client.reports.length}`}>
        <ul className="card divide-y divide-line overflow-hidden">
          {client.reports.map((r, i) => (
            <li key={i}>
              <a href={r.url ?? undefined} className="flex items-center gap-3 px-5 py-3 transition-colors duration-150 hover:bg-raised">
                <span className="tabular w-16 shrink-0 text-[13px] text-ink-muted">{quarterLabel(r.year, r.q)}</span>
                <span className="min-w-0 flex-1 truncate text-[14px]">{r.inHouse ? `${r.firm} (own staff)` : r.firm}</span>
                <span className="tabular shrink-0 text-[14px] font-semibold">{money(r.amount)}</span>
                <span aria-hidden className="shrink-0 text-[12px] text-ink-faint">↗</span>
              </a>
            </li>
          ))}
        </ul>
      </Section>
    </main>
  );
}
