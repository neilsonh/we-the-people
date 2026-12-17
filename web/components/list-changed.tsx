import { STATE_NAMES } from "@/lib/people";

export function ListChanged({ state, changedOn, list }: { state: string; changedOn: string; list: "legislators" | "committees" }) {
  const day = new Date(`${changedOn}T12:00:00Z`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
  return (
    <p className="text-[14px] leading-relaxed text-ink-muted">
      {STATE_NAMES[state] ?? state}’s {list === "legislators" ? "list of legislators" : "committee lists"} last changed on{" "}
      <span className="font-medium text-ink">{day}</span>. {list === "legislators" ? "Anyone sworn in" : "Any changes"} since then{" "}
      {list === "legislators" ? "isn’t" : "aren’t"} here yet.
    </p>
  );
}
