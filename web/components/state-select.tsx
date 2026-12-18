"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { STATE_NAMES } from "@/lib/people";

export function StateSelect({ state, base, states }: { state: string; base: string; states?: string[] }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  return (
    <label className={`relative transition-opacity duration-150 ${pending ? "opacity-60" : ""}`}>
      <span className="sr-only">State</span>
      <select
        value={state}
        onChange={(e) => {
          const next = e.target.value;
          startTransition(() => router.replace(next ? `${base}${base.includes("?") ? "&" : "?"}state=${next}` : base, { scroll: false }));
        }}
        className={`h-9 ${states ? "w-56" : "w-36"} appearance-none truncate rounded-full md:w-48 pl-4 pr-9 text-[16px] font-medium focus:outline-none focus:ring-2 focus:ring-ink/20 md:text-[14px] ${state ? "bg-ink text-bg" : "bg-fill text-ink"}`}
      >
        <option value="">All states</option>
        {Object.entries(STATE_NAMES)
          .filter(([code]) => !states || states.includes(code))
          .sort((a, b) => a[1].localeCompare(b[1]))
          .map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
      </select>
      <span aria-hidden className={`pointer-events-none absolute right-4 top-1/2 size-1.5 -translate-y-[70%] rotate-45 border-b-[1.5px] border-r-[1.5px] ${state ? "border-bg" : "border-ink"}`} />
    </label>
  );
}
