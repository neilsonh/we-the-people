import Link from "next/link";
import { quarterLabel, type Quarter } from "@/lib/lobbying";
import { kindName, kindOf } from "@/lib/legislation";
import { billLabel, compactMoney } from "@/lib/people";

export function QuarterBars({ quarters }: { quarters: Quarter[] }) {
  const most = Math.max(1, ...quarters.map((x) => x.amount));
  return (
    <div className="card p-5">
      <div className="flex h-44 items-stretch gap-2 md:gap-3">
        {quarters.map((x) => (
          <div key={`${x.year}-${x.q}`} className="flex h-full min-w-0 flex-1 flex-col items-center justify-end gap-1.5">
            <span className="tabular text-[11px] font-semibold md:text-[12px]">{compactMoney(x.amount)}</span>
            <div className="w-full max-w-14 rounded-t-md bg-ink" style={{ height: `calc((100% - 40px) * ${x.amount / most})`, minHeight: x.amount ? 2 : 0 }} />
            <span className="tabular text-[11px] text-ink-muted md:text-[12px]">{quarterLabel(x.year, x.q)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function Row({ href, title, detail, value }: { href?: string; title: string; detail?: string; value?: string | null }) {
  const body = (
    <>
      <div className="min-w-0 flex-1">
        <p className="truncate text-[15px] font-medium">{title}</p>
        {detail && <p className="truncate text-[12px] text-ink-muted">{detail}</p>}
      </div>
      {value && <span className="tabular shrink-0 text-[15px] font-semibold">{value}</span>}
      {href && (
        <span aria-hidden className="shrink-0 text-ink-faint">
          ›
        </span>
      )}
    </>
  );
  return (
    <li>
      {href ? (
        <Link href={href} className="flex items-center gap-3 px-5 py-3 transition-colors duration-150 hover:bg-raised">
          {body}
        </Link>
      ) : (
        <div className="flex items-center gap-3 px-5 py-3">{body}</div>
      )}
    </li>
  );
}

export function BillRows({ bills, unit }: { bills: { id: string; type: string; number: number; title: string; count: number }[]; unit: [string, string] }) {
  return (
    <ul className="card divide-y divide-line overflow-hidden">
      {bills.map((b) => (
        <Row
          key={b.id}
          href={`/bills/${b.id}`}
          title={b.title}
          detail={`${billLabel(b.type, b.number)} · ${kindName(kindOf(b.type, b.title), b.type)} · ${b.count.toLocaleString("en-US")} ${b.count === 1 ? unit[0] : unit[1]}`}
        />
      ))}
    </ul>
  );
}

export function money(value: number) {
  return value > 0 ? compactMoney(value) : "Under $5K";
}
