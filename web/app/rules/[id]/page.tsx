import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Pill } from "@/components/kind-tag";
import { LevelSync } from "@/components/level";
import { RuleItem, RuleStatus } from "@/components/rule";
import { Section } from "@/components/subpage";
import { longDate, plural } from "@/lib/format";
import { loadRule, type RuleDetail } from "@/lib/load-rules";
import { codeParts, daysUntil, dcToday, ruleKind, ruleMeaning, ruleSteps, SHOW_LABELS, showFor } from "@/lib/rules";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const rule = await loadRule(decodeURIComponent((await params).id));
  return { title: rule ? rule.title : "Not found" };
}

function Steps({ rule, today }: { rule: RuleDetail; today: string }) {
  const steps = ruleSteps(rule, today);
  const reached = steps.filter((s) => s.done).length;
  return (
    <ol className="card grid gap-0 p-5" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0, 1fr))` }}>
      {steps.map((s, i) => (
        <li key={i} className="relative flex flex-col items-center text-center">
          {i > 0 && <span className={`absolute right-1/2 top-[7px] h-[2px] w-full ${i < reached ? "bg-ink" : "bg-fill"}`} aria-hidden />}
          <span className={`relative z-10 h-4 w-4 rounded-full border-2 ${s.done ? "border-ink bg-ink" : "border-ink-faint bg-surface"}`} />
          <span className={`mt-2 text-[12px] font-semibold leading-tight md:text-[13px] ${s.done ? "text-ink" : "text-ink-faint"}`}>{s.label}</span>
          <span className="tabular mt-0.5 text-[11px] text-ink-muted md:text-[12px]">{longDate(s.date) ?? "No date given"}</span>
        </li>
      ))}
    </ol>
  );
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 px-5 py-3 md:flex-row md:gap-6">
      <dt className="shrink-0 text-[13px] font-medium text-ink-muted md:w-44">{label}</dt>
      <dd className="tabular min-w-0 text-[14px] leading-relaxed">{children}</dd>
    </div>
  );
}

export default async function RulePage({ params }: { params: Params }) {
  const rule = await loadRule(decodeURIComponent((await params).id));
  if (!rule) notFound();
  const today = dcToday();
  const show = showFor(rule.type);
  const kind = ruleKind(rule.type, rule.subtype);
  const open = rule.type === "Proposed Rule" && rule.closes !== null && daysUntil(rule.closes, today) >= 0;
  const code = codeParts(rule.code);
  const documents = [
    { label: "Read it on FederalRegister.gov", url: rule.url },
    { label: "Printed version (PDF)", url: rule.pdf },
    { label: "Plain text", url: rule.text },
  ].filter((d) => d.url);
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <LevelSync level="federal" />
      <Link href={show === "open" ? "/rules" : `/rules?show=${show}`} className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink">
        <span aria-hidden className="text-[20px] leading-none">‹</span> {SHOW_LABELS[show]}
      </Link>

      <header className="mt-5">
        <p className="tabular text-[13px] font-semibold uppercase tracking-wide text-ink-muted">
          {[kind + (rule.orderNumber ? ` ${rule.orderNumber}` : ""), ...rule.agencies.slice(-1)].join(" · ")}
        </p>
        <h1 className="mt-2 font-display text-[26px] font-bold leading-tight tracking-tight md:text-[34px]">{rule.title}</h1>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Pill tone="line">{kind}</Pill>
          {rule.type !== "Presidential Document" && <RuleStatus rule={rule} today={today} />}
          {rule.significant && <Pill>Flagged significant</Pill>}
        </div>
        <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-ink-muted">{ruleMeaning(rule.type, rule.subtype)}</p>
      </header>

      <div className="mt-6">
        <Steps rule={rule} today={today} />
      </div>

      {open && rule.commentUrl && (
        <div className="card mt-3 flex flex-col items-start justify-between gap-3 p-5 md:flex-row md:items-center">
          <p className="text-[15px] leading-relaxed">
            Anyone can comment until <span className="font-semibold">{longDate(rule.closes)}</span>. The agency has to read the comments before it decides.
          </p>
          <a href={rule.commentUrl} className="press shrink-0 rounded-full bg-ink px-4 py-2 text-[14px] font-semibold text-bg">
            Comment on Regulations.gov ↗
          </a>
        </div>
      )}

      {(rule.abstract || rule.dates) && (
        <Section title="What it does" aside={rule.abstract ? "In the agency’s own words" : undefined}>
          <div className="card space-y-3 p-5">
            {rule.abstract && <p className="text-[15px] leading-relaxed">{rule.abstract}</p>}
            {rule.dates && <p className="text-[14px] leading-relaxed text-ink-muted">{rule.dates}</p>}
          </div>
        </Section>
      )}

      {rule.related.length > 0 && (
        <Section title="Same rulemaking" aside={plural(rule.related.length, "other document")}>
          <ul className="card divide-y divide-line overflow-hidden">
            {rule.related.map((r) => (
              <RuleItem key={r.id} rule={r} today={today} />
            ))}
          </ul>
          <p className="mt-3 text-[13px] leading-relaxed text-ink-faint">Documents the agency filed under the same tracking number.</p>
        </Section>
      )}

      {rule.corrections.length > 0 && (
        <Section title="Corrections">
          <ul className="card divide-y divide-line overflow-hidden">
            {rule.corrections.map((r) => (
              <RuleItem key={r.id} rule={r} today={today} />
            ))}
          </ul>
        </Section>
      )}

      <Section title="Details">
        <dl className="card divide-y divide-line overflow-hidden">
          {rule.offices.length > 0 && (
            <Fact label={rule.offices.length === 1 ? "Agency" : "Agencies"}>
              {rule.offices.map((o, i) => (
                <span key={i} className="block">
                  {o.slug && rule.type !== "Presidential Document" ? (
                    <Link href={`/rules?${show === "final" ? "show=final&" : ""}agency=${o.slug}`} className="underline decoration-line underline-offset-4 hover:decoration-ink">
                      {o.name}
                    </Link>
                  ) : (
                    o.name
                  )}
                </span>
              ))}
            </Fact>
          )}
          {rule.action && <Fact label="Filed as">{rule.action}</Fact>}
          {rule.correctionOf && (
            <Fact label="Corrects">
              <Link href={`/rules/${rule.correctionOf}`} className="underline decoration-line underline-offset-4 hover:decoration-ink">
                Document {rule.correctionOf}
              </Link>
            </Fact>
          )}
          <Fact label="Published">{longDate(rule.published)}</Fact>
          {rule.citation && (
            <Fact label="Federal Register">
              {rule.citation}
              {rule.pages ? ` · ${plural(rule.pages, "page")}` : ""}
            </Fact>
          )}
          <Fact label="Document number">{rule.id}</Fact>
          {rule.numbers.length > 0 && <Fact label="Tracking number">{rule.numbers.join(", ")}</Fact>}
          {rule.dockets.length > 0 && <Fact label="Docket">{rule.dockets.join(", ")}</Fact>}
          {code.length > 0 && <Fact label="Federal code it changes">{code.join(" · ")}</Fact>}
          {rule.topics.length > 0 && <Fact label="Topics">{rule.topics.join(", ")}</Fact>}
        </dl>
      </Section>

      {documents.length > 0 && (
        <Section title="Documents">
          <ul className="card divide-y divide-line overflow-hidden">
            {documents.map((d) => (
              <li key={d.label}>
                <a href={d.url ?? undefined} className="flex items-center justify-between gap-3 px-5 py-3 text-[14px] transition-colors duration-150 hover:bg-raised">
                  <span className="min-w-0 truncate">{d.label}</span>
                  <span className="shrink-0 text-[12px] text-ink-muted">↗</span>
                </a>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </main>
  );
}
