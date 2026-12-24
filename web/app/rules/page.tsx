import type { Metadata } from "next";
import Link from "next/link";
import { AgencySelect } from "@/components/agency-select";
import { LevelSync } from "@/components/level";
import { RuleItem } from "@/components/rule";
import { Empty } from "@/components/subpage";
import { longDate, plural } from "@/lib/format";
import { loadRuleAgencies, loadRuleCounts, loadRules } from "@/lib/load-rules";
import { dcToday, SHOW_LABELS, SHOW_SHORT_LABELS, showOf, SHOWS, type Show } from "@/lib/rules";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Rules" };

const PAGE = 40;

const ABOUT: Record<Show, string> = {
  open: "Drafts from federal agencies that anyone can still comment on. Soonest deadline first.",
  final: "Rules that federal agencies have finished. Newest first.",
  president: "Executive orders, proclamations and other documents signed by the President. Newest first.",
};

const NONE: Record<Show, string> = {
  open: "Nothing is open for comment",
  final: "No final rules",
  president: "No documents from the President yet.",
};

function address(show: Show, agency: string, shown?: number) {
  const query = new URLSearchParams();
  if (show !== "open") query.set("show", show);
  if (agency && show !== "president") query.set("agency", agency);
  if (shown) query.set("n", String(shown));
  return `/rules${query.size ? `?${query}` : ""}`;
}

type Search = Promise<Record<string, string | string[] | undefined>>;

export default async function RulesPage({ searchParams }: { searchParams: Search }) {
  const params = await searchParams;
  const show = showOf(params.show);
  const today = dcToday();
  const agencies = await loadRuleAgencies();
  const agency = typeof params.agency === "string" && agencies.some((a) => a.slug === params.agency) ? params.agency : "";
  const asked = Number(typeof params.n === "string" ? params.n : PAGE);
  const shown = Number.isInteger(asked) && asked >= PAGE && asked <= 5000 ? asked : PAGE;
  const [{ rows, total }, counts] = await Promise.all([loadRules(show, today, agency, shown), loadRuleCounts(today)]);
  const agencyName = agencies.find((a) => a.slug === agency)?.name;
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
      <LevelSync level="federal" />
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">Rules and orders</h1>
      <p className="tabular mt-1 text-[15px] text-ink-muted">
        From the Federal Register, the government’s daily record.{counts.latest ? ` Latest issue ${longDate(counts.latest)}.` : ""}
      </p>

      <nav aria-label="Show" className="mt-6 grid grid-cols-3 gap-1 rounded-full bg-fill p-1">
        {SHOWS.map((s) => (
          <Link
            key={s}
            href={address(s, agency)}
            scroll={false}
            aria-current={s === show ? "page" : undefined}
            className={`press truncate rounded-full px-2 py-1.5 text-center text-[13px] font-medium md:text-[15px] ${
              s === show ? "bg-surface text-ink shadow-[0_1px_3px_rgb(0_0_0/0.12)]" : "text-ink-muted hover:text-ink"
            }`}
          >
            <span className="md:hidden">{SHOW_SHORT_LABELS[s]}</span>
            <span className="hidden md:inline">{SHOW_LABELS[s]}</span>
          </Link>
        ))}
      </nav>

      <div className="mt-5 flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <p className="max-w-xl text-[15px] leading-relaxed text-ink-muted">{ABOUT[show]}</p>
        {show !== "president" && <AgencySelect agency={agency} base={address(show, "")} agencies={agencies} />}
      </div>

      <p className="tabular mt-6 text-[13px] text-ink-faint">
        {show === "open" && total > 0
          ? `${plural(total, "proposed rule")} open${counts.closingSoon && !agency ? `, ${counts.closingSoon} closing within a week` : ""}`
          : plural(total, show === "final" ? "final rule" : show === "open" ? "proposed rule" : "document")}
        {agencyName && show !== "president" ? ` from the ${agencyName}` : ""}
      </p>
      <div className="mt-3">
        {rows.length === 0 ? (
          <Empty>
            {NONE[show]}
            {show !== "president" && (agencyName ? ` from the ${agencyName}.` : ".")}
          </Empty>
        ) : (
          <div className="card overflow-hidden">
            <ul className="divide-y divide-line">
              {rows.map((r) => (
                <RuleItem key={r.id} rule={r} today={today} />
              ))}
            </ul>
            {total > rows.length && (
              <Link
                href={address(show, agency, shown + PAGE)}
                scroll={false}
                className="block border-t border-line px-5 py-3.5 text-[14px] font-semibold transition-colors duration-150 hover:bg-raised"
              >
                Show {Math.min(PAGE, total - rows.length)} more
              </Link>
            )}
          </div>
        )}
      </div>
    </main>
  );
}
