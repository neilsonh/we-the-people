import assert from "node:assert/strict";
import { test } from "node:test";
import { clientHref } from "./lobbying.ts";

test("organization links keep the exact filed name", () => {
  assert.equal(clientHref("UBER TECHNOLOGIES, INC."), "/lobbying/clients/UBER%20TECHNOLOGIES%2C%20INC.");
  assert.equal(decodeURIComponent(clientHref("AT&T SERVICES / INC").split("/").pop()!), "AT&T SERVICES / INC");
});
