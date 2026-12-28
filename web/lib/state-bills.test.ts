import assert from "node:assert/strict";
import { test } from "node:test";
import { describedText, isStateResolution, kindLabel, lawDate, optionLabel, provisions, slugOf, stateBillId, stateOutcome, stateVoteId, tookPart, vetoStands } from "./state-bills.ts";

const NONE = { passedLower: null, passedUpper: null, passedLegislature: null, signed: null, vetoed: null, becameLaw: null };

test("a bill or vote address is the id without its prefix, and only a real id comes back", () => {
  const slug = "97df973a-237b-4477-af4a-980e43e73abd";
  assert.equal(slugOf(`ocd-bill/${slug}`), slug);
  assert.equal(stateBillId(slug), `ocd-bill/${slug}`);
  assert.equal(stateVoteId(slug), `ocd-vote/${slug}`);
  assert.equal(stateBillId("hr1-119"), null);
  assert.equal(stateVoteId("x' or 1=1"), null);
});

test("the kind is the state's own first label", () => {
  assert.equal(kindLabel("bill"), "Bill");
  assert.equal(kindLabel("joint resolution,constitutional amendment"), "Joint resolution");
  assert.equal(kindLabel(null), "Bill");
  assert.equal(isStateResolution("concurrent resolution"), true);
  assert.equal(isStateResolution("bill,appropriation"), false);
});

test("a bill with no recorded step is only introduced", () => {
  assert.deepEqual(stateOutcome("NH", "bill", NONE), { label: "Introduced", final: false, moved: false });
});

test("each chamber is called what the state calls it", () => {
  assert.equal(stateOutcome("NH", "bill", { ...NONE, passedLower: "2026-02-05" }).label, "Passed the House");
  assert.equal(stateOutcome("CA", "bill", { ...NONE, passedLower: "2026-02-05" }).label, "Passed the Assembly");
  assert.equal(stateOutcome("NH", "bill", { ...NONE, passedUpper: "2026-02-05" }).label, "Passed the Senate");
  assert.equal(stateOutcome("NE", "bill", { ...NONE, passedLegislature: "2026-02-05" }).label, "Passed the Legislature");
  assert.equal(stateOutcome("DC", "bill", { ...NONE, passedLegislature: "2026-02-05" }).label, "Passed the Council");
  assert.equal(stateOutcome("UT", "resolution", { ...NONE, passedLegislature: "2026-02-05" }).label, "Adopted");
  assert.equal(stateOutcome("OH", "bill", { ...NONE, passedLegislature: "2026-02-05" }).label, "Passed");
  assert.equal(stateOutcome("NH", "bill", { ...NONE, passedLower: "2026-02-05", passedUpper: "2026-03-01" }).label, "Passed both chambers");
  assert.equal(stateOutcome("NH", "resolution", { ...NONE, passedLower: "2026-02-05" }).label, "Adopted by the House");
});

test("signed and became law are only said when the state recorded them", () => {
  const passed = { ...NONE, passedLower: "2026-02-05", passedUpper: "2026-03-01" };
  assert.deepEqual(stateOutcome("NH", "bill", { ...passed, signed: "2026-03-10" }), { label: "Signed by the governor", final: true, moved: true });
  assert.equal(stateOutcome("DC", "bill", { ...passed, signed: "2026-03-10" }).label, "Signed by the mayor");
  assert.equal(stateOutcome("OH", "bill", { ...passed, becameLaw: "2026-03-10" }).label, "Became law");
  assert.equal(lawDate({ ...passed, signed: "2026-03-10", becameLaw: "2026-03-12" }), "2026-03-12");
});

test("a veto stands unless the bill became law after it", () => {
  const vetoed = { ...NONE, passedLower: "2026-02-05", passedUpper: "2026-03-01", vetoed: "2026-03-10" };
  assert.equal(stateOutcome("NH", "bill", vetoed).label, "Vetoed");
  assert.equal(vetoStands({ ...vetoed, becameLaw: "2026-03-20" }), false);
  assert.equal(stateOutcome("NH", "bill", { ...vetoed, becameLaw: "2026-03-20" }).label, "Became law");
  assert.equal(stateOutcome("NH", "bill", { ...vetoed, signed: "2026-03-01" }).label, "Vetoed");
});

test("vote options read plainly and unknown ones are shown as the state wrote them", () => {
  assert.equal(optionLabel("yes"), "Yes");
  assert.equal(optionLabel("not voting"), "Not voting");
  assert.equal(optionLabel("paired"), "paired");
  assert.equal(tookPart("no"), true);
  assert.equal(tookPart("excused"), false);
});

test("a bill's highlighted provisions keep their order and nesting", () => {
  assert.deepEqual(provisions("This bill:\n- requires:\n  - a form - and fee; and\n- makes changes."), [
    { text: "This bill:", depth: null },
    { text: "requires:", depth: 0 },
    { text: "a form - and fee; and", depth: 1 },
    { text: "makes changes.", depth: 0 },
  ]);
  assert.deepEqual(provisions(null), []);
});

test("the full text link opens the version the description came from", () => {
  const at = (name: string) => `https://le.utah.gov/Session/2026/bills/${name}.pdf`;
  const files = [at("introduced/HB0399S02"), at("introduced/CP HB0399 To HB0399S01"), at("introduced/HB0399S01"), at("introduced/HB0399")];
  assert.equal(describedText("HB0399S01", files), at("introduced/HB0399S01"));
  const amended = [at("amended/AV_HB0399S01_2026-02-13_11-06-23"), at("amended/AV_HB0399S01_2026-02-20_09-00-00"), at("amended/AV_HB0399_2026-02-25_09-00-00")];
  assert.equal(describedText("HB0399S01", [...files, ...amended]), amended[1]);
  assert.equal(describedText("HB0399S01", [...files, ...amended, at("enrolled/HB0399")]), at("enrolled/HB0399"));
  assert.equal(describedText("HB0399S03", files), null);
  assert.equal(describedText(null, files), null);
});
