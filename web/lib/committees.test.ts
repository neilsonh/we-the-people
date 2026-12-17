import assert from "node:assert/strict";
import { test } from "node:test";
import { committeeName, committeeRole } from "./committees.ts";

test("committee names drop the chamber but keep the subject", () => {
  assert.equal(committeeName("House Committee on House Administration"), "House Administration");
  assert.equal(committeeName("House Permanent Select Committee on Intelligence"), "Intelligence");
  assert.equal(committeeName("Senate Committee on the Budget"), "Budget");
  assert.equal(committeeName("Joint Committee of Congress on the Library"), "Library");
  assert.equal(committeeName("Joint Economic Committee"), "Joint Economic Committee");
});

test("a vice chair from the minority is its top member", () => {
  assert.equal(committeeRole("Vice Chairman", "minority"), "Top minority member");
  assert.equal(committeeRole("Vice Chair", "majority"), "Vice chair");
});
