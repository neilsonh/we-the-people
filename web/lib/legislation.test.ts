import assert from "node:assert/strict";
import { test } from "node:test";
import { didPass, kindEffect, kindName, kindOf, outcome, parseBillId, shortOfTwoThirds, voteResult, isResolution, passedWithoutCount } from "./legislation.ts";

const none = { passedHouse: null, passedSenate: null, toPresident: null, vetoed: null, becameLaw: null };
const day = "2025-09-16";

test("each type of legislation says whether it can become law", () => {
  const effect = (type: string, title = "") => [kindName(kindOf(type, title), type), kindEffect(kindOf(type, title))];
  assert.deepEqual(effect("s"), ["Bill", "can become law"]);
  assert.deepEqual(effect("sjres", "A joint resolution providing for congressional disapproval"), ["Joint resolution", "can become law"]);
  assert.deepEqual(effect("hconres"), ["Concurrent resolution", "not a law"]);
  assert.deepEqual(effect("sres"), ["Senate resolution", "not a law"]);
  assert.deepEqual(effect("hres"), ["House resolution", "not a law"]);
});

test("joint resolutions that propose amendments are not treated as bills", () => {
  for (const title of [
    "Proposing an amendment to the Constitution of the United States relative to term limits.",
    "A joint resolution proposing an amendment to the Constitution of the United States",
    ".Proposing a balanced budget amendment to the Constitution requiring",
  ])
    assert.equal(kindOf("hjres", title), "amendment");
});

test("a passage nobody counted says how it passed", () => {
  assert.equal(passedWithoutCount("Passed/agreed to in Senate: Passed Senate with an amendment by Unanimous Consent."), "by unanimous consent");
  assert.equal(passedWithoutCount("On motion to suspend the rules and pass the bill Agreed to by voice vote."), "by voice vote");
  assert.equal(passedWithoutCount("On agreeing to the resolution Agreed to without objection."), "without objection");
  assert.equal(passedWithoutCount("On passage Passed by the Yeas and Nays: 215 - 214 (Roll no. 145)."), null);
  assert.equal(passedWithoutCount("H. Res. 293 is considered passed House."), null);
});

test("a resolution is adopted and a bill is passed", () => {
  const simple = outcome("simple", "sres", { ...none, passedSenate: day });
  assert.deepEqual(simple, { label: "Adopted by the Senate", final: true, moved: true });
  assert.equal(outcome("concurrent", "hconres", { ...none, passedHouse: day }).label, "Adopted by the House");
  assert.equal(outcome("concurrent", "hconres", { ...none, passedHouse: day, passedSenate: day }).label, "Adopted by both chambers");
  assert.equal(outcome("bill", "hr", { ...none, passedHouse: day }).label, "Passed the House");
  assert.equal(outcome("bill", "hr", { ...none, passedHouse: day, passedSenate: day }).label, "Passed both chambers");
  assert.equal(outcome("amendment", "hjres", { ...none, passedHouse: day, passedSenate: day }).label, "Sent to the states");
  assert.equal(outcome("bill", "hr", none).moved, false);
});

test("a law passed over a veto is a law", () => {
  const dates = { passedHouse: day, passedSenate: day, toPresident: day, vetoed: day, becameLaw: null };
  assert.equal(outcome("bill", "hr", dates).label, "Vetoed");
  assert.equal(outcome("bill", "hr", { ...dates, becameLaw: day }).label, "Became law");
});

test("vote results read the way each chamber records them", () => {
  assert.deepEqual(["Passed", "Agreed to", "Nomination Confirmed", "Joint Resolution Passed"].map(didPass), [true, true, true, true]);
  assert.deepEqual(["Failed", "Bill Defeated", "Nomination Rejected", "Veto Sustained"].map(didPass), [false, false, false, false]);
  assert.equal(voteResult("simple", true), "Adopted");
  assert.equal(voteResult("bill", true), "Passed");
  assert.equal(voteResult("simple", false), "Failed");
});

test("a majority can still fall short of two-thirds", () => {
  assert.equal(shortOfTwoThirds("2/3 YEA-AND-NAY", 250, 173), true);
  assert.equal(shortOfTwoThirds("2/3 YEA-AND-NAY", 205, 216), false);
  assert.equal(shortOfTwoThirds("YEA-AND-NAY", 218, 205), false);
});

test("bill ids split into type, number and Congress", () => {
  assert.deepEqual(parseBillId("hconres48-119"), { type: "hconres", number: 48, congress: 119 });
  assert.equal(parseBillId(null), null);
});

test("only simple and concurrent resolutions count as resolutions", () => {
  assert.deepEqual(["hr", "s", "hjres", "sjres"].map(isResolution), [false, false, false, false]);
  assert.deepEqual(["hres", "sres", "hconres", "sconres"].map(isResolution), [true, true, true, true]);
});
