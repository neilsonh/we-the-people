import Link from "next/link";
import { Pill } from "@/components/kind-tag";
import { longDate, shortDate } from "@/lib/format";
import type { RuleRow } from "@/lib/load-rules";
import { daysUntil, ruleKind, timeLeft } from "@/lib/rules";

export function RuleStatus({ rule: r, today }: { rule: RuleRow; today: string }) {
  if (r.type === "Proposed Rule") {
    if (!r.closes || daysUntil(r.closes, today) < 0) return <Pill>Proposed</Pill>;
    return <Pill tone={daysUntil(r.closes, today) <= 7 ? "strong" : "line"}>{timeLeft(r.closes, today)}</Pill>;
  }
  if (r.type === "Rule") {
    if (!r.effective) return <Pill>Final</Pill>;
    return daysUntil(r.effective, today) > 0 ? <Pill tone="line">Takes effect {shortDate(r.effective)}</Pill> : <Pill>In effect</Pill>;
  }
  return <Pill>{[ruleKind(r.type, r.subtype), r.orderNumber].filter(Boolean).join(" ")}</Pill>;
}

export function RuleItem({ rule: r, today }: { rule: RuleRow; today: string }) {
  const open = r.type === "Proposed Rule" && r.closes && daysUntil(r.closes, today) >= 0;
  const presidential = r.type === "Presidential Document";
  return (
    <li>
      <Link href={`/rules/${r.id}`} className="block px-5 py-3.5 transition-colors duration-150 hover:bg-raised">
        <div className="flex flex-col-reverse items-start justify-between gap-x-3 gap-y-1.5 md:flex-row">
          <p className="line-clamp-2 text-[15px] font-medium leading-snug">{r.title}</p>
          <span className="shrink-0">
            <RuleStatus rule={r} today={today} />
          </span>
        </div>
        <p className="tabular mt-1 line-clamp-2 text-[12px] text-ink-muted">
          {!presidential && <span className="font-semibold text-ink">{ruleKind(r.type, r.subtype)}</span>}
          {!presidential && r.agencies.length > 0 && ` · ${r.agencies.join(", ")}`}
          {!presidential && " · "}
          {open ? `Comments close ${longDate(r.closes)}` : presidential && r.signed ? `Signed ${longDate(r.signed)}` : `Published ${longDate(r.published)}`}
          {r.significant && " · Flagged significant"}
        </p>
      </Link>
    </li>
  );
}
