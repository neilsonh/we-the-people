export const SHOWS = ["open", "final", "president"] as const;
export type Show = (typeof SHOWS)[number];

export const SHOW_LABELS: Record<Show, string> = { open: "Open for comment", final: "Final rules", president: "From the President" };

export const SHOW_SHORT_LABELS: Record<Show, string> = { open: "Open", final: "Final", president: "President" };

export const SHARED_NUMBER_LIMIT = 12;

export function showOf(value: unknown): Show {
  return SHOWS.find((s) => s === value) ?? "open";
}

export function showFor(type: string): Show {
  if (type === "Proposed Rule") return "open";
  return type === "Rule" ? "final" : "president";
}

const PRESIDENTIAL: Record<string, string> = {
  "Executive Order": "Executive order",
  Proclamation: "Proclamation",
  Memorandum: "Memorandum",
  Determination: "Determination",
  Notice: "Notice",
  "Presidential Order": "Presidential order",
};

export function ruleKind(type: string, subtype: string | null) {
  if (type === "Proposed Rule") return "Proposed rule";
  if (type === "Rule") return "Final rule";
  return (subtype && PRESIDENTIAL[subtype]) || "Presidential document";
}

const MEANINGS: Record<string, string> = {
  "Proposed rule": "A draft from a federal agency. It has no force yet, and the agency has to take public comments before it can make it final.",
  "Final rule": "Decided by a federal agency under a law Congress already passed. It carries the force of law once it takes effect.",
  "Executive order": "An instruction from the President to federal agencies. It does not need a vote in Congress.",
  Proclamation: "A formal announcement from the President. Most mark an occasion; some carry legal force.",
  Memorandum: "A written instruction from the President to federal agencies.",
  Determination: "A finding a law requires the President to make before an action can go ahead.",
  Notice: "A formal notice from the President, most often keeping a national emergency in place for another year.",
};

export function ruleMeaning(type: string, subtype: string | null) {
  return MEANINGS[ruleKind(type, subtype)] ?? "A document from the President, published in the Federal Register.";
}

export function dcToday(now = new Date()) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(now);
}

export function daysUntil(date: string, today: string) {
  return Math.round((Date.parse(`${date.slice(0, 10)}T00:00:00Z`) - Date.parse(`${today.slice(0, 10)}T00:00:00Z`)) / 86_400_000);
}

export function timeLeft(closes: string, today: string) {
  const days = daysUntil(closes, today);
  if (days < 0) return "Closed";
  if (days === 0) return "Closes today";
  return days === 1 ? "1 day left" : `${days} days left`;
}

export type Dated = { type: string; published: string; signed: string | null; closes: string | null; effective: string | null };
export type Step = { label: string; date: string | null; done: boolean };

export function ruleSteps(doc: Dated, today: string): Step[] {
  const reached = (date: string | null) => Boolean(date) && daysUntil(date as string, today) <= 0;
  const step = (before: string, after: string, date: string | null): Step => ({ label: reached(date) ? after : before, date, done: reached(date) });
  if (doc.type === "Proposed Rule") return [step("Proposed", "Proposed", doc.published), step("Comments close", "Comments closed", doc.closes)];
  if (doc.type === "Rule") return [step("Published", "Published", doc.published), step("Takes effect", "In effect", doc.effective)];
  return [step("Signed", "Signed", doc.signed), step("Published", "Published", doc.published)];
}

export function codeParts(references: { title: number | null; part: string | null }[]) {
  const byTitle = new Map<number, string[]>();
  for (const r of references) {
    if (r.title === null || r.title === undefined) continue;
    const parts = byTitle.get(r.title) ?? [];
    if (r.part && !parts.includes(r.part)) parts.push(r.part);
    byTitle.set(r.title, parts);
  }
  return [...byTitle.entries()].sort((a, b) => a[0] - b[0]).map(([title, parts]) => `${title} CFR${parts.length ? ` ${parts.join(", ")}` : ""}`);
}
