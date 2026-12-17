export type Kind = "bill" | "joint" | "amendment" | "concurrent" | "simple";

export type Dates = {
  passedHouse: string | null;
  passedSenate: string | null;
  toPresident: string | null;
  vetoed: string | null;
  becameLaw: string | null;
};

const PROPOSES_AMENDMENT = /^\W*(a joint resolution )?proposing .*amendments? to the constitution/i;

export function kindOf(type: string, officialTitle = ""): Kind {
  if (type === "hr" || type === "s") return "bill";
  if (type.endsWith("jres")) return PROPOSES_AMENDMENT.test(officialTitle) ? "amendment" : "joint";
  return type.endsWith("conres") ? "concurrent" : "simple";
}

export function canBecomeLaw(kind: Kind) {
  return kind === "bill" || kind === "joint";
}

export function isResolution(type: string) {
  return type.endsWith("res") && !type.endsWith("jres");
}

export function kindName(kind: Kind, type: string) {
  if (kind === "simple") return type.startsWith("s") ? "Senate resolution" : "House resolution";
  return { bill: "Bill", joint: "Joint resolution", amendment: "Constitutional amendment", concurrent: "Concurrent resolution" }[kind];
}

export function kindEffect(kind: Kind) {
  if (kind === "amendment") return "needs the states";
  return canBecomeLaw(kind) ? "can become law" : "not a law";
}

export function kindMeaning(kind: Kind, type: string) {
  const chamber = type.startsWith("s") ? "Senate" : "House";
  return {
    bill: "A bill becomes law if the House and Senate both pass it and the president signs it, or if Congress overrides a veto.",
    joint: "A joint resolution works like a bill. It becomes law if both chambers pass it and the president signs it, or if Congress overrides a veto.",
    amendment:
      "This would change the Constitution. It needs two-thirds of both chambers and then three-fourths of the states. The president does not sign it.",
    concurrent: "The House and Senate both vote on this, but it never goes to the president and does not become law.",
    simple: `Only the ${chamber} votes on this. It states the ${chamber}’s position or sets its own rules. It does not become law.`,
  }[kind];
}

export function outcome(kind: Kind, type: string, d: Dates): { label: string; final: boolean; moved: boolean } {
  const passed = [d.passedHouse && "House", d.passedSenate && "Senate"].filter(Boolean);
  const step = (label: string, final = false) => ({ label, final, moved: true });
  if (d.becameLaw) return step("Became law", true);
  if (passed.length === 0) return { label: "Introduced", final: false, moved: false };
  if (kind === "simple") return step(`Adopted by the ${type.startsWith("s") ? "Senate" : "House"}`, true);
  if (kind === "concurrent") return passed.length === 2 ? step("Adopted by both chambers", true) : step(`Adopted by the ${passed[0]}`);
  if (kind === "amendment") return passed.length === 2 ? step("Sent to the states") : step(`Passed the ${passed[0]}`);
  if (d.vetoed) return step("Vetoed", true);
  if (d.toPresident) return step("Sent to the president");
  return passed.length === 2 ? step("Passed both chambers") : step(`Passed the ${passed[0]}`);
}

export function parseBillId(id: string | null) {
  const found = /^([a-z]+)(\d+)-(\d+)$/.exec(id ?? "");
  return found ? { type: found[1], number: Number(found[2]), congress: Number(found[3]) } : null;
}

export function voteResult(kind: Kind | null, passed: boolean) {
  if (!passed) return "Failed";
  return kind === "simple" || kind === "concurrent" ? "Adopted" : "Passed";
}

const COUNTED = /yea-nay|yeas and nays|recorded vote|roll no|record vote/i;

export function passedWithoutCount(text: string) {
  if (COUNTED.test(text)) return null;
  if (/by unanimous consent/i.test(text)) return "by unanimous consent";
  if (/by voice vote/i.test(text)) return "by voice vote";
  return /without objection/i.test(text) ? "without objection" : null;
}

export function didPass(result: string | null) {
  return !/fail|reject|defeat|veto sustained|not (agreed|passed|confirmed|invoked)/i.test(result ?? "");
}

export function shortOfTwoThirds(requires: string | null, yea: number | null, nay: number | null) {
  return /2\/3/.test(requires ?? "") && yea !== null && nay !== null && yea > nay && yea < ((yea + nay) * 2) / 3;
}
