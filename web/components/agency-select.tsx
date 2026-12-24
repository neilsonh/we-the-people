"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";

export function AgencySelect({ agency, base, agencies }: { agency: string; base: string; agencies: { slug: string; name: string }[] }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  return (
    <label className={`relative block transition-opacity duration-150 ${pending ? "opacity-60" : ""}`}>
      <span className="sr-only">Agency</span>
      <select
        value={agency}
        onChange={(e) => {
          const next = e.target.value;
          startTransition(() => router.replace(next ? `${base}${base.includes("?") ? "&" : "?"}agency=${next}` : base, { scroll: false }));
        }}
        className={`h-9 w-full appearance-none truncate rounded-full pl-4 pr-9 text-[16px] font-medium focus:outline-none focus:ring-2 focus:ring-ink/20 md:w-72 md:text-[14px] ${agency ? "bg-ink text-bg" : "bg-fill text-ink"}`}
      >
        <option value="">All agencies</option>
        {agencies.map((a) => (
          <option key={a.slug} value={a.slug}>
            {a.name}
          </option>
        ))}
      </select>
      <span aria-hidden className={`pointer-events-none absolute right-4 top-1/2 size-1.5 -translate-y-[70%] rotate-45 border-b-[1.5px] border-r-[1.5px] ${agency ? "border-bg" : "border-ink"}`} />
    </label>
  );
}
