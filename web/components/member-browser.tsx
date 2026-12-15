"use client";

import { useMemo, useState } from "react";
import { MemberPhoto } from "@/components/member-photo";
import { matches, seatLabel, type Chamber, type Member, type Party } from "@/lib/members";

const PARTY_FILTERS: { value: Party | ""; label: string }[] = [
  { value: "", label: "Everyone" },
  { value: "D", label: "Democrats" },
  { value: "R", label: "Republicans" },
  { value: "I", label: "Independents" },
];

const PARTY_TEXT: Record<Party, string> = { D: "text-dem", R: "text-rep", I: "text-ind" };

export function MemberBrowser({ members }: { members: Member[] }) {
  const [chamber, setChamber] = useState<Chamber>("senate");
  const [state, setState] = useState("");
  const [party, setParty] = useState<Party | "">("");
  const [query, setQuery] = useState("");

  const inChamber = useMemo(() => members.filter((m) => m.chamber === chamber), [members, chamber]);
  const states = useMemo(() => [...new Set(members.map((m) => m.state))].sort(), [members]);
  const shown = inChamber.filter((m) => matches(m, { state, party, query }));
  const counts = (["R", "D", "I"] as Party[])
    .map((p) => ({ party: p, count: inChamber.filter((m) => m.party === p).length }))
    .filter((c) => c.count > 0);
  const filtered = state !== "" || party !== "" || query.trim() !== "";

  const clear = () => {
    setState("");
    setParty("");
    setQuery("");
  };

  return (
    <main className="mx-auto max-w-7xl px-4 pb-24 pt-10 md:px-8 md:pt-14">
      <header className="flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">We the People</h1>
          <p className="mt-2 text-ink-muted">Everyone serving in Congress today.</p>
        </div>
        <div role="tablist" aria-label="Chamber" className="inline-flex self-start rounded-full bg-line/60 p-1">
          {(["senate", "house"] as Chamber[]).map((c) => (
            <button
              key={c}
              role="tab"
              aria-selected={chamber === c}
              onClick={() => setChamber(c)}
              className={`rounded-full px-5 py-2 text-sm font-medium transition-transform duration-150 ease-[var(--ease-out)] active:scale-[0.97] ${
                chamber === c ? "bg-surface text-ink shadow-sm" : "text-ink-muted hover:text-ink"
              }`}
            >
              {c === "senate" ? "Senate" : "House"}
              <span className="ml-2 tabular-nums text-ink-faint">
                {members.filter((m) => m.chamber === c).length}
              </span>
            </button>
          ))}
        </div>
      </header>

      <p className="mt-8 text-sm text-ink-muted">
        {counts.map((c, i) => (
          <span key={c.party}>
            {i > 0 && ", "}
            <span className={`font-semibold tabular-nums ${PARTY_TEXT[c.party]}`}>{c.count}</span>{" "}
            {c.party === "R" ? "Republicans" : c.party === "D" ? "Democrats" : c.count === 1 ? "Independent" : "Independents"}
          </span>
        ))}
      </p>

      <div className="mt-4 flex flex-col gap-3 border-b border-line pb-6 md:flex-row md:items-center">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by name"
          aria-label="Search by name"
          className="h-10 w-full rounded-full border border-line bg-surface px-4 text-sm text-ink placeholder:text-ink-faint focus:border-ink-faint focus:outline-none md:w-64"
        />
        <select
          value={state}
          onChange={(e) => setState(e.target.value)}
          aria-label="State"
          className="h-10 rounded-full border border-line bg-surface px-4 text-sm text-ink focus:border-ink-faint focus:outline-none"
        >
          <option value="">All states</option>
          {states.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <div className="flex flex-wrap gap-2">
          {PARTY_FILTERS.map((f) => (
            <button
              key={f.label}
              onClick={() => setParty(f.value)}
              aria-pressed={party === f.value}
              className={`h-10 rounded-full border px-4 text-sm transition-transform duration-150 ease-[var(--ease-out)] active:scale-[0.97] ${
                party === f.value
                  ? "border-ink bg-ink text-bg"
                  : "border-line bg-surface text-ink-muted hover:text-ink"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {shown.length === 0 ? (
        <div className="py-24 text-center">
          <p className="font-medium">No one matches those filters.</p>
          <button onClick={clear} className="mt-3 text-sm text-ink-muted underline underline-offset-4 hover:text-ink">
            Clear filters
          </button>
        </div>
      ) : (
        <>
          {filtered && (
            <p className="mt-6 text-sm text-ink-faint tabular-nums">
              {shown.length} of {inChamber.length}
            </p>
          )}
          <ul className="mt-8 grid grid-cols-[repeat(auto-fill,minmax(120px,1fr))] gap-x-4 gap-y-10">
            {shown.map((m) => (
              <li key={m.id} className="flex flex-col items-center text-center">
                <MemberPhoto member={m} />
                <p className="mt-4 line-clamp-2 text-sm font-medium leading-snug">{m.name}</p>
                <p className="mt-1 text-xs text-ink-faint">{seatLabel(m)}</p>
              </li>
            ))}
          </ul>
        </>
      )}
    </main>
  );
}
