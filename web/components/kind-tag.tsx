import { kindEffect, kindName, kindOf } from "@/lib/legislation";

export function Pill({ children, tone = "quiet" }: { children: React.ReactNode; tone?: "strong" | "line" | "quiet" }) {
  const tones = { strong: "border-ink bg-ink text-bg", line: "border-ink text-ink", quiet: "border-transparent bg-fill text-ink-muted" };
  return <span className={`inline-block whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${tones[tone]}`}>{children}</span>;
}

export function KindTag({ type, title }: { type: string; title?: string }) {
  const kind = kindOf(type, title);
  return (
    <span className="text-[12px] text-ink-muted">
      <span className="font-semibold text-ink">{kindName(kind, type)}</span> · {kindEffect(kind)}
    </span>
  );
}
