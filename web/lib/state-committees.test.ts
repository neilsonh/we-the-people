import assert from "node:assert/strict";
import { test } from "node:test";
import { roleOrder, slugOf, stateCommitteeId, stateRole } from "./state-committees.ts";

test("roles read the same however the state spelled them", () => {
  assert.equal(stateRole("chair"), "Chair");
  assert.equal(stateRole("ex-officio"), "Ex officio");
  assert.equal(stateRole("esoficio"), "Ex officio");
  assert.equal(stateRole("vice-chair"), "Vice chair");
  assert.equal(stateRole("vice=presidente"), "Vicepresidente");
  assert.equal(stateRole("vice-presidenta"), "Vicepresidenta");
  assert.equal(stateRole("ranking republican member"), "Ranking Republican member");
});

test("plain members and stray text get no role", () => {
  assert.equal(stateRole("member"), null);
  assert.equal(stateRole("chris"), null);
});

test("chairs come first, then vice chairs and ranking members, then everyone else", () => {
  const order = ["member", "ex officio", "secretary", "vice chair", "co-chair"].sort((a, b) => roleOrder(stateRole(a)) - roleOrder(stateRole(b)));
  assert.deepEqual(order, ["co-chair", "vice chair", "secretary", "ex officio", "member"]);
  assert.equal(roleOrder(stateRole("vicepresidente")), 2);
  assert.equal(roleOrder(stateRole("presidenta")), 0);
});

test("only state committee ids turn into Open States ids", () => {
  const slug = "585cfd5f-dcae-4fb6-a762-b203f1c826de";
  assert.equal(stateCommitteeId(slug), `ocd-organization/${slug}`);
  assert.equal(slugOf(`ocd-organization/${slug}`), slug);
  assert.equal(stateCommitteeId("HSAG15"), null);
});
