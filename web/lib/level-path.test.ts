import assert from "node:assert/strict";
import { test } from "node:test";
import { levelHome } from "./level-path.ts";

test("switching level keeps you in the same section", () => {
  assert.equal(levelHome("/people/abc/votes", "state"), "/people");
  assert.equal(levelHome("/committees", "federal"), "/committees");
  assert.equal(levelHome("/map", "state"), "/map");
});

test("sections that exist at one level only send you to the other level's front page", () => {
  assert.equal(levelHome("/", "state"), "/bills");
  assert.equal(levelHome("/leaderboards", "state"), "/bills");
  assert.equal(levelHome("/lobbying/firms/12", "state"), "/bills");
  assert.equal(levelHome("/bills/1234", "federal"), "/");
  assert.equal(levelHome("/bills", "state"), "/bills");
});
