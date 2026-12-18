import Link from "next/link";
import { STATE_NAMES } from "@/lib/people";

export function StateBillsLink({ state }: { state?: string }) {
  return (
    <Link
      href={state ? `/bills?state=${state}` : "/bills"}
      className="press inline-flex items-center gap-1 rounded-full bg-fill px-3.5 py-1.5 text-[14px] font-medium text-ink hover:bg-raised"
    >
      {state ? `Bills in ${STATE_NAMES[state] ?? state}` : "Bills in the states"}
      <span aria-hidden className="text-[17px] leading-none text-ink-faint">›</span>
    </Link>
  );
}
