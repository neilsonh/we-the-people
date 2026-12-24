import assert from "node:assert/strict";
import { test } from "node:test";
import { codeParts, daysUntil, dcToday, ruleKind, ruleMeaning, ruleSteps, showFor, showOf, timeLeft } from "./rules.ts";

test("an unknown view falls back to open for comment", () => {
  assert.equal(showOf("final"), "final");
  assert.equal(showOf("nonsense"), "open");
  assert.equal(showOf(undefined), "open");
  assert.equal(showOf(["final"]), "open");
});

test("each document type belongs to one view", () => {
  assert.equal(showFor("Proposed Rule"), "open");
  assert.equal(showFor("Rule"), "final");
  assert.equal(showFor("Presidential Document"), "president");
});

test("documents are named in plain words", () => {
  assert.equal(ruleKind("Proposed Rule", null), "Proposed rule");
  assert.equal(ruleKind("Rule", null), "Final rule");
  assert.equal(ruleKind("Presidential Document", "Executive Order"), "Executive order");
  assert.equal(ruleKind("Presidential Document", "Other"), "Presidential document");
  assert.equal(ruleKind("Presidential Document", null), "Presidential document");
});

test("every kind has an explanation", () => {
  assert.match(ruleMeaning("Proposed Rule", null), /draft/);
  assert.match(ruleMeaning("Rule", null), /force of law/);
  assert.match(ruleMeaning("Presidential Document", "Other"), /President/);
});

test("the day in Washington is used, not the day in UTC", () => {
  assert.equal(dcToday(new Date("2026-12-24T03:00:00Z")), "2026-12-23");
  assert.equal(dcToday(new Date("2026-12-24T15:00:00Z")), "2026-12-24");
});

test("days are counted between calendar dates", () => {
  assert.equal(daysUntil("2027-02-22", "2026-12-24"), 60);
  assert.equal(daysUntil("2026-12-24", "2026-12-24"), 0);
  assert.equal(daysUntil("2026-12-20", "2026-12-24"), -4);
});

test("a deadline reads as time left", () => {
  assert.equal(timeLeft("2027-02-22", "2026-12-24"), "60 days left");
  assert.equal(timeLeft("2026-12-25", "2026-12-24"), "1 day left");
  assert.equal(timeLeft("2026-12-24", "2026-12-24"), "Closes today");
  assert.equal(timeLeft("2026-12-23", "2026-12-24"), "Closed");
});

test("a proposed rule runs from proposal to the end of comments", () => {
  const doc = { type: "Proposed Rule", published: "2026-12-22", signed: null, closes: "2027-02-22", effective: null };
  assert.deepEqual(ruleSteps(doc, "2026-12-24"), [
    { label: "Proposed", date: "2026-12-22", done: true },
    { label: "Comments close", date: "2027-02-22", done: false },
  ]);
  assert.equal(ruleSteps(doc, "2027-03-01")[1].label, "Comments closed");
});

test("a final rule runs from publication to taking effect", () => {
  const doc = { type: "Rule", published: "2026-11-23", signed: null, closes: null, effective: "2027-01-22" };
  assert.deepEqual(ruleSteps(doc, "2026-12-24")[1], { label: "Takes effect", date: "2027-01-22", done: false });
  assert.deepEqual(ruleSteps(doc, "2027-01-22")[1], { label: "In effect", date: "2027-01-22", done: true });
  assert.deepEqual(ruleSteps({ ...doc, effective: null }, "2026-12-24")[1], { label: "Takes effect", date: null, done: false });
});

test("a presidential document runs from signing to publication", () => {
  const doc = { type: "Presidential Document", published: "2026-12-16", signed: "2026-12-10", closes: null, effective: null };
  assert.deepEqual(ruleSteps(doc, "2026-12-24").map((s) => s.label), ["Signed", "Published"]);
});

test("parts of the federal code are grouped by title", () => {
  assert.deepEqual(codeParts([{ title: 29, part: "500" }, { title: 45, part: "98" }, { title: 29, part: "795" }, { title: 29, part: "500" }]), ["29 CFR 500, 795", "45 CFR 98"]);
  assert.deepEqual(codeParts([{ title: 3, part: null }, { title: null, part: "1" }]), ["3 CFR"]);
});
