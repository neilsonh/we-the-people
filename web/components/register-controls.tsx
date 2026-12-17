"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, useTransition } from "react";
import { PARTY_PLURALS, STATE_NAMES, type Level, type Party } from "@/lib/people";

const CHAMBERS: Record<Level, { value: string; label: string }[]> = {
  federal: [
    { value: "", label: "Both" },
    { value: "senate", label: "Senate" },
    { value: "house", label: "House" },
  ],
  state: [
    { value: "", label: "All" },
    { value: "executive", label: "Statewide" },
    { value: "upper", label: "Senate" },
    { value: "lower", label: "House" },
  ],
};

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={on}
      className={`press h-9 shrink-0 rounded-full px-4 text-[14px] font-medium ${
        on ? "bg-ink text-bg" : "bg-fill text-ink hover:bg-ink/10"
      }`}
    >
      {children}
    </button>
  );
}

function useGo() {
  const router = useRouter();
  const path = usePathname();
  const params = useSearchParams();
  const [pending, startTransition] = useTransition();
  const go = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params.toString());
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    next.delete("n");
    startTransition(() => router.replace(`${path}${next.size ? `?${next}` : ""}`, { scroll: false }));
  };
  return { go, pending };
}

export function LevelSwitch({ level }: { level: Level }) {
  const { go } = useGo();
  return (
    <div className="flex rounded-[10px] bg-fill p-[3px]" role="tablist" aria-label="Level">
        {(["federal", "state"] as Level[]).map((l) => (
          <button
            key={l}
            role="tab"
            type="button"
            aria-selected={level === l}
            onClick={() => go({ level: l === "federal" ? "" : l, chamber: "", state: "" })}
            className={`press flex-1 rounded-[8px] py-1.5 text-[14px] font-semibold ${
              level === l ? "bg-surface text-ink shadow-[0_1px_3px_rgb(0_0_0/0.12)]" : "text-ink-muted"
            }`}
          >
            {l === "federal" ? "Congress" : "States"}
          </button>
        ))}
      </div>
  );
}

export function RegisterControls({
  level,
  state,
  chamber,
  party,
  query,
  states,
}: {
  level: Level;
  state: string;
  chamber: string;
  party: Party | "";
  query: string;
  states: string[];
}) {
  const { go, pending } = useGo();
  const [text, setText] = useState(query);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
  }, []);

  const onSearch = (value: string) => {
    setText(value);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => go({ q: value.trim() }), 220);
  };

  return (
    <div className="flex flex-col gap-4" data-pending={pending || undefined}>
      <div className="flex flex-col gap-3 md:flex-row">
        <label className="relative flex-1">
          <span className="sr-only">Search by name</span>
          <input
            type="search"
            value={text}
            onChange={(e) => onSearch(e.target.value)}
            placeholder="Search by name"
            autoComplete="off"
            className="h-10 w-full rounded-[10px] bg-fill px-3.5 text-[16px] text-ink placeholder:text-ink-faint focus:outline-none focus:ring-2 focus:ring-ink/20 md:text-[15px]"
          />
        </label>
        <label className="md:w-64">
          <span className="sr-only">State</span>
          <select
            value={state}
            onChange={(e) => go({ state: e.target.value })}
            className="h-10 w-full appearance-none rounded-[10px] bg-fill px-3.5 text-[16px] text-ink focus:outline-none focus:ring-2 focus:ring-ink/20 md:text-[15px]"
          >
            <option value="">All states</option>
            {states.map((s) => (
              <option key={s} value={s}>
                {STATE_NAMES[s] ?? s}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] md:mx-0 md:px-0">
        {CHAMBERS[level].map((c) => (
          <Chip key={c.label} on={chamber === c.value} onClick={() => go({ chamber: c.value })}>
            {c.label}
          </Chip>
        ))}
        <span className="mx-1 w-px shrink-0 self-stretch bg-line" aria-hidden />
        {(["", "R", "D", "I"] as (Party | "")[]).map((p) => (
          <Chip key={p || "all"} on={party === p} onClick={() => go({ party: p })}>
            {p ? PARTY_PLURALS[p] : "Any party"}
          </Chip>
        ))}
      </div>
    </div>
  );
}
