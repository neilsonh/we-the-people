import { stateChamber } from "./people.ts";

const PREFIX = { bill: "ocd-bill/", vote: "ocd-vote/" };
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

export type StateDates = {
  passedLower: string | null;
  passedUpper: string | null;
  passedLegislature: string | null;
  signed: string | null;
  vetoed: string | null;
  becameLaw: string | null;
};

export function slugOf(id: string) {
  return id.slice(id.indexOf("/") + 1);
}

export function stateBillId(slug: string) {
  return UUID.test(slug) ? `${PREFIX.bill}${slug}` : null;
}

export function stateVoteId(slug: string) {
  return UUID.test(slug) ? `${PREFIX.vote}${slug}` : null;
}

export function kindLabel(kind: string | null) {
  const first = (kind ?? "").split(",")[0].trim();
  return first ? first[0].toUpperCase() + first.slice(1) : "Bill";
}

export function isStateResolution(kind: string | null) {
  return /resolution|memorial|proclamation|commemoration/.test((kind ?? "").split(",")[0]);
}

export function signer(state: string) {
  return state === "DC" ? "mayor" : "governor";
}

export function lawDate(d: StateDates) {
  return d.becameLaw ?? d.signed;
}

export function vetoStands(d: StateDates) {
  const law = lawDate(d);
  return Boolean(d.vetoed && (!law || d.vetoed > law));
}

export function hasOneChamber(state: string) {
  return state === "NE" || state === "DC";
}

export function passedChambers(state: string, d: StateDates) {
  return (
    [
      ["lower", d.passedLower],
      ["upper", d.passedUpper],
      ["legislature", d.passedLegislature],
    ] as const
  )
    .filter(([, date]) => date)
    .map(([chamber]) => stateChamber(state, chamber));
}

export function stateOutcome(state: string, kind: string | null, d: StateDates): { label: string; final: boolean; moved: boolean } {
  const step = (label: string, final = false) => ({ label, final, moved: true });
  if (vetoStands(d)) return step("Vetoed", true);
  if (d.becameLaw) return step("Became law", true);
  if (d.signed) return step(`Signed by the ${signer(state)}`, true);
  const passed = passedChambers(state, d);
  const verb = isStateResolution(kind) ? "Adopted by" : "Passed";
  if (d.passedLower && d.passedUpper) return step(`${verb} both chambers`);
  if (d.passedLegislature && !hasOneChamber(state)) return step(verb.split(" ")[0]);
  if (passed.length > 0) return step(`${verb} the ${passed[0]}`);
  return { label: "Introduced", final: false, moved: false };
}

const OPTIONS: Record<string, string> = {
  yes: "Yes",
  no: "No",
  absent: "Absent",
  excused: "Excused",
  "not voting": "Not voting",
  abstain: "Abstained",
  other: "Other",
};

export const OPTION_ORDER = Object.keys(OPTIONS);

export function optionLabel(option: string) {
  return OPTIONS[option] ?? option;
}

export function tookPart(option: string) {
  return option === "yes" || option === "no";
}

export type Provision = { text: string; depth: number | null };

export function provisions(highlights: string | null): Provision[] {
  return (highlights ?? "")
    .split("\n")
    .filter(Boolean)
    .map((line) => {
      const bullet = /^( *)- (.*)$/.exec(line);
      return bullet ? { text: bullet[2], depth: bullet[1].length / 2 } : { text: line, depth: null };
    });
}

export function describedText(version: string | null, urls: string[]) {
  if (!version) return null;
  const amended = urls.filter((url) => url.includes(`/AV_${version}_`)).sort();
  return urls.find((url) => url.includes("/enrolled/")) ?? amended.at(-1) ?? urls.find((url) => url.endsWith(`/${version}.pdf`)) ?? null;
}
