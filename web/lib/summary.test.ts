import assert from "node:assert/strict";
import { test } from "node:test";
import { splitSummary } from "./summary.ts";

const LONG = "The act also pays for other things. ".repeat(20).trim();

test("a long summary opens with its first paragraph and keeps the rest", () => {
  assert.deepEqual(splitSummary(`Homeland Security Act, 2026.\n\nThis act funds the department.\n\n${LONG}`), {
    lead: ["This act funds the department."],
    rest: [LONG],
  });
});

test("a short summary is shown whole", () => {
  assert.deepEqual(splitSummary("<p><b>Test Act</b></p><p>This bill buys radios.</p><p>It ends in 2030.</p>"), {
    lead: ["This bill buys radios.", "It ends in 2030."],
    rest: [],
  });
});

test("an opening that leads into a list keeps the list", () => {
  assert.deepEqual(splitSummary(`This bill bans\n\n- some devices; and\n- their parts.\n\n${LONG}`), {
    lead: ["This bill bans", "- some devices; and\n- their parts."],
    rest: [LONG],
  });
});
