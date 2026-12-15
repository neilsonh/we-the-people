import assert from "node:assert/strict";
import { test } from "node:test";
import { initials, matches, photoChoices, seatLabel, smallPhoto, sortMembers, type Member } from "./members.ts";

const member = (over: Partial<Member>): Member => ({
  id: "X",
  name: "Pat Example",
  lastName: "Example",
  party: "D",
  state: "UT",
  district: null,
  chamber: "senate",
  photo: null,
  officialPhoto: null,
  ...over,
});

test("senators show their state, representatives their district", () => {
  assert.equal(seatLabel(member({})), "UT");
  assert.equal(seatLabel(member({ chamber: "house", district: 3 })), "UT-3");
  assert.equal(seatLabel(member({ chamber: "house", state: "WY", district: 0 })), "WY at-large");
});

test("photos load at the smaller size", () => {
  assert.equal(
    smallPhoto("https://unitedstates.github.io/images/congress/450x550/C000127.jpg"),
    "https://unitedstates.github.io/images/congress/225x275/C000127.jpg",
  );
  assert.equal(smallPhoto(null), null);
});

test("the official photo is the fallback", () => {
  const larger = "https://unitedstates.github.io/images/congress/450x550/A1.jpg";
  const official = "https://www.congress.gov/img/member/a_200.jpg";
  assert.deepEqual(photoChoices(member({ photo: larger, officialPhoto: official })), [
    "https://unitedstates.github.io/images/congress/225x275/A1.jpg",
    official,
  ]);
  assert.deepEqual(photoChoices(member({})), []);
});

test("initials skip middle initials and suffixes", () => {
  assert.equal(initials("Maria Elvira Salazar"), "MS");
  assert.equal(initials("David J. Taylor"), "DT");
  assert.equal(initials("Gilbert Ray Cisneros, Jr."), "GC");
  assert.equal(initials("Nicholas J. Begich III"), "NB");
});

test("members sort by state, then district, then last name", () => {
  const sorted = sortMembers([
    member({ id: "b", state: "UT", lastName: "Lee" }),
    member({ id: "a", state: "AK", lastName: "Sullivan" }),
    member({ id: "c", state: "UT", lastName: "Curtis" }),
  ]);
  assert.deepEqual(
    sorted.map((m) => m.id),
    ["a", "c", "b"],
  );
});

test("filters combine state, party and name", () => {
  const pat = member({});
  assert.ok(matches(pat, { state: "", party: "", query: "" }));
  assert.ok(matches(pat, { state: "UT", party: "D", query: "exam" }));
  assert.ok(!matches(pat, { state: "CA", party: "", query: "" }));
  assert.ok(!matches(pat, { state: "", party: "R", query: "" }));
  assert.ok(!matches(pat, { state: "", party: "", query: "lee" }));
});
