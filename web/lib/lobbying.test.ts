import assert from "node:assert/strict";
import { test } from "node:test";
import { clientHref, completeQuarters, quarterLabel } from "./lobbying.ts";

test("quarters still being downloaded are left out of the totals", () => {
  const quarters = [
    { year: 2025, q: 4, reports: 23000, amount: 1 },
    { year: 2026, q: 1, reports: 21000, amount: 1 },
    { year: 2026, q: 2, reports: 120, amount: 1 },
  ];
  assert.deepEqual(
    completeQuarters(quarters).map((x) => quarterLabel(x.year, x.q)),
    ["Q4 2025", "Q1 2026"],
  );
});

test("organization links keep the exact filed name", () => {
  assert.equal(clientHref("UBER TECHNOLOGIES, INC."), "/lobbying/clients/UBER%20TECHNOLOGIES%2C%20INC.");
  assert.equal(decodeURIComponent(clientHref("AT&T SERVICES / INC").split("/").pop()!), "AT&T SERVICES / INC");
});
