import { STATE_NAMES } from "@/lib/people";

export function ListChanged({ state, changedOn }: { state: string; changedOn: string }) {
  const day = new Date(`${changedOn}T12:00:00Z`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
  return (
    <p className="text-[14px] leading-relaxed text-ink-muted">
      {STATE_NAMES[state] ?? state}’s list of legislators last changed on <span className="font-medium text-ink">{day}</span>. Anyone sworn in since
      then isn’t here yet.
    </p>
  );
}
