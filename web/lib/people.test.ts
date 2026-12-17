import assert from "node:assert/strict";
import { test } from "node:test";
import { compactMoney, federalPhotos, initials, officeLabel, ordinal, partyCode, partyName, yearsSince } from "./people.ts";

test("state party labels fold into the four party codes", () => {
  assert.equal(partyCode("state", "Democratic-Farmer-Labor"), "D");
  assert.equal(partyCode("state", "Republican"), "R");
  assert.equal(partyCode("state", "Independent"), "I");
  assert.equal(partyCode("state", "Partido Nuevo Progresista"), "O");
  assert.equal(partyCode("federal", "ID"), "O");
  assert.equal(partyName("state", null), "No party listed");
});

test("offices read the way people say them", () => {
  const base = { level: "federal" as const, title: null };
  assert.equal(officeLabel({ ...base, chamber: "senate", state: "AK", district: null }), "U.S. Senate · Alaska");
  assert.equal(officeLabel({ ...base, chamber: "house", state: "AK", district: "0" }), "U.S. House · Alaska at-large");
  assert.equal(officeLabel({ ...base, chamber: "house", state: "AL", district: "12" }), "U.S. House · Alabama 12th");
  const state = { level: "state" as const, district: null };
  assert.equal(officeLabel({ ...state, chamber: "executive", state: "CO", title: "Secretary Of State" }), "Secretary of State of Colorado");
  assert.equal(officeLabel({ ...state, chamber: "lower", state: "CA", district: "5", title: null }), "State Assembly · California District 5");
  assert.equal(officeLabel({ ...state, chamber: "legislature", state: "DC", district: "Ward 1", title: null }), "Council · District of Columbia Ward 1");
});

test("ordinals handle the teens", () => {
  assert.deepEqual([1, 2, 3, 4, 11, 12, 13, 21, 112].map(ordinal), ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "112th"]);
});

test("initials skip middle initials and suffixes", () => {
  assert.equal(initials("Nicholas J. Begich III"), "NB");
  assert.equal(initials("Cher"), "C");
});

test("money is short and keeps its sign", () => {
  assert.equal(compactMoney(1_412_000), "$1.4M");
  assert.equal(compactMoney(939_000), "$939K");
  assert.equal(compactMoney(-2_000_000), "−$2M");
  assert.equal(compactMoney(null), null);
});

test("federal photos prefer the small size, then the official one", () => {
  assert.deepEqual(federalPhotos("https://x/450x550/A.jpg", "https://y/b.jpg"), ["https://x/225x275/A.jpg", "https://y/b.jpg"]);
  assert.deepEqual(federalPhotos(null, null), []);
});

test("years in office count whole years", () => {
  assert.equal(yearsSince("2003-01-03", new Date("2026-12-16T00:00:00Z")), 23);
  assert.equal(yearsSince(null), null);
});
