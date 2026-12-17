import { PARTIES, PARTY_NAMES, PARTY_PLURALS, type Party } from "@/lib/people";

export const PARTY_BG: Record<Party, string> = { D: "bg-dem", R: "bg-rep", I: "bg-ind", O: "bg-oth" };
export const PARTY_TEXT: Record<Party, string> = { D: "text-dem", R: "text-rep", I: "text-ind", O: "text-oth" };

export function PartyBar({ counts, label }: { counts: Partial<Record<Party, number>>; label?: string }) {
  const total = PARTIES.reduce((sum, p) => sum + (counts[p] ?? 0), 0);
  const shown = PARTIES.filter((p) => (counts[p] ?? 0) > 0);
  return (
    <div>
      {label && (
        <div className="mb-2 flex items-baseline justify-between text-[13px]">
          <span className="font-medium text-ink-muted">{label}</span>
          <span className="tabular text-ink-faint">{total.toLocaleString("en-US")}</span>
        </div>
      )}
      <div className="flex h-2.5 gap-[2px] overflow-hidden rounded-full" role="img" aria-label={shown.map((p) => `${counts[p]} ${PARTY_PLURALS[p]}`).join(", ")}>
        {shown.map((p) => (
          <div key={p} className={PARTY_BG[p]} style={{ flexGrow: counts[p] }} />
        ))}
        {total === 0 && <div className="flex-1 bg-fill" />}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
        {shown.map((p) => (
          <span key={p} className="tabular">
            <span className={`font-semibold ${PARTY_TEXT[p]}`}>{(counts[p] ?? 0).toLocaleString("en-US")}</span>{" "}
            <span className="text-ink-muted">{counts[p] === 1 ? PARTY_NAMES[p] : PARTY_PLURALS[p]}</span>
          </span>
        ))}
      </div>
    </div>
  );
}
