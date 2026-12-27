import assert from "node:assert/strict";
import { test } from "node:test";
import { isStateResolution, kindLabel, lawDate, optionLabel, slugOf, stateBillId, stateOutcome, stateVoteId, tookPart, vetoStands } from "./state-bills.ts";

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
