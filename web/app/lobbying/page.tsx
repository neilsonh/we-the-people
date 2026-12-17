import type { Metadata } from "next";
import { BillRows, QuarterBars, Row } from "@/components/lobbying";
import { StatTile } from "@/components/stat-tile";
import { Empty, Section } from "@/components/subpage";
import { clientHref, firmHref, quarterLabel } from "@/lib/lobbying";
import { loadLobbyingOverview } from "@/lib/load-lobbying";
import { compactMoney, count } from "@/lib/people";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Lobbying" };

export default async function LobbyingPage() {
  const data = await loadLobbyingOverview();
  const label = data.latest ? quarterLabel(data.latest.year, data.latest.q) : null;
  return (
    <main className="mx-auto max-w-5xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
      <h1 className="font-display text-[40px] font-bold leading-none tracking-tight md:text-[52px]">Lobbying</h1>
      <p className="mt-3 text-[17px] text-ink-muted">
        {label ? `Federal lobbying reports through ${label}, with amounts as each report states them.` : "No lobbying reports yet."}
      </p>

      {!data.latest ? (
        <div className="mt-8">
          <Empty>Lobbying reports will appear once the collector downloads them.</Empty>
        </div>
      ) : (
        <>
          <Section title={label!}>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatTile label="Reported spending" value={compactMoney(data.totals.amount)} />
              <StatTile label="Organizations paying" value={count(data.totals.clients)} />
              <StatTile label="Firms paid" value={count(data.totals.firms)} />
              <StatTile label="Bills named" value={count(data.totals.bills)} />
            </div>
          </Section>

          <Section title="Spending by quarter">
            <QuarterBars quarters={data.quarters} />
          </Section>

          <div className="grid gap-x-6 lg:grid-cols-2">
            <Section title="Biggest spenders" aside={label}>
              <ul className="card divide-y divide-line overflow-hidden">
                {data.clients.map((c) => (
                  <Row key={c.name} href={clientHref(c.name)} title={c.name} detail={`${c.count} ${c.count === 1 ? "filer" : "filers"}`} value={compactMoney(c.amount)} />
                ))}
              </ul>
            </Section>

            <Section title="Top firms" aside={label}>
              <ul className="card divide-y divide-line overflow-hidden">
                {data.firms.map((f) => (
                  <Row key={f.id} href={firmHref(f.id)} title={f.name} detail={`${f.count} ${f.count === 1 ? "client" : "clients"}`} value={compactMoney(f.amount)} />
                ))}
              </ul>
            </Section>
          </div>

          <Section title="Most-lobbied bills" aside={label}>
            <BillRows bills={data.bills} unit={["organization", "organizations"]} />
          </Section>

          <Section title="Top issues" aside={label}>
            <ul className="card divide-y divide-line overflow-hidden">
              {data.issues.map((i) => (
                <Row key={i.issue} title={i.issue} value={`${count(i.count)} organizations`} />
              ))}
            </ul>
          </Section>
        </>
      )}
    </main>
  );
}
