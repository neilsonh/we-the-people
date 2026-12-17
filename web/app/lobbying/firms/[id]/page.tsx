import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { BillRows, QuarterBars, Row, money } from "@/components/lobbying";
import { StatTile } from "@/components/stat-tile";
import { Section } from "@/components/subpage";
import { clientHref } from "@/lib/lobbying";
import { loadFirm } from "@/lib/load-lobbying";
import { compactMoney, count } from "@/lib/people";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

async function firm(params: Params) {
  const id = Number((await params).id);
  return Number.isInteger(id) ? loadFirm(id) : null;
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  return { title: (await firm(params))?.name ?? "Not found" };
}

export default async function FirmPage({ params }: { params: Params }) {
  const data = await firm(params);
  if (!data) notFound();
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <Link href="/lobbying" className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink">
        <span aria-hidden className="text-[20px] leading-none">‹</span> Lobbying
      </Link>
      <header className="mt-5">
        <p className="text-[13px] font-semibold uppercase tracking-wide text-ink-muted">Lobbying firm</p>
        <h1 className="mt-1 font-display text-[28px] font-bold leading-tight tracking-tight md:text-[36px]">{data.name}</h1>
        {data.description && <p className="mt-2 text-[15px] text-ink-muted">{data.description}</p>}
      </header>

      <div className="mt-8 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatTile label="Reported income" value={compactMoney(data.total)} />
        <StatTile label="Clients" value={count(data.clients.length)} />
        <StatTile label="Bills named" value={count(data.billCount)} />
        <StatTile label="Lobbyists" value={count(data.lobbyistCount)} />
      </div>

      <Section title="By quarter">
        <QuarterBars quarters={data.quarters} />
      </Section>

      <Section title="Who paid them" aside={`${data.clients.length}`}>
        <ul className="card divide-y divide-line overflow-hidden">
          {data.clients.map((c) => (
            <Row key={c.name} href={clientHref(c.name)} title={c.name} detail={`${c.count} ${c.count === 1 ? "report" : "reports"}`} value={money(c.amount)} />
          ))}
        </ul>
      </Section>

      {data.bills.length > 0 && (
        <Section title="Bills they named" aside={data.billCount > data.bills.length ? `Top ${data.bills.length} of ${data.billCount}` : undefined}>
          <BillRows bills={data.bills} unit={["client", "clients"]} />
        </Section>
      )}

      {data.lobbyists.length > 0 && (
        <Section title="Lobbyists" aside={data.lobbyistCount > data.lobbyists.length ? `${data.lobbyists.length} of ${data.lobbyistCount}` : `${data.lobbyistCount}`}>
          <ul className="card divide-y divide-line overflow-hidden">
            {data.lobbyists.map((l) => (
              <li key={l.name} className="px-5 py-3">
                <p className="text-[15px] font-medium">{l.name}</p>
                {l.position && <p className="mt-0.5 text-[13px] leading-snug text-ink-muted">Formerly: {l.position}</p>}
              </li>
            ))}
          </ul>
        </Section>
      )}
    </main>
  );
}
