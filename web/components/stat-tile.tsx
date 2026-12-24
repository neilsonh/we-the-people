import Link from "next/link";
import { fitSize } from "@/lib/fit";

export function StatTile({
  label,
  value,
  detail,
  meter,
  href,
}: {
  label: string;
  value: string | null;
  detail?: string | null;
  meter?: { value: number; median: number | null; max?: number };
  href?: string;
}) {
  const max = meter?.max ?? 100;
  const at = (n: number) => `${Math.min(100, Math.max(0, (n / max) * 100))}%`;
  const body = (
    <>
      <p className="flex items-center justify-between gap-2 text-[13px] font-medium text-ink-muted">
        {label}
        {href && <span aria-hidden className="text-[17px] leading-none text-ink-faint">›</span>}
      </p>
      <p className="tabular mt-2 font-display text-[30px] font-semibold leading-none tracking-tight" style={value ? { fontSize: fitSize(value, 30) } : undefined}>
        {value ?? <span className="text-ink-faint">—</span>}
      </p>
      {meter && (
        <div className="relative mt-4 h-1.5 rounded-full bg-fill" aria-hidden>
          <div className="absolute inset-y-0 left-0 rounded-full bg-ink" style={{ width: at(meter.value) }} />
          {meter.median !== null && (
            <div
              className="absolute -top-1 h-3.5 w-[2px] -translate-x-1/2 rounded-full bg-ink-faint"
              style={{ left: at(meter.median) }}
            />
          )}
        </div>
      )}
      {detail && <p className="tabular mt-auto pt-3 text-[13px] leading-snug text-ink-faint">{detail}</p>}
    </>
  );
  const className = "card @container flex min-h-[132px] flex-col p-5";
  return href ? (
    <Link href={href} className={`${className} press transition-colors duration-150 hover:bg-raised`}>
      {body}
    </Link>
  ) : (
    <div className={className}>{body}</div>
  );
}
