import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { databaseUrl, rootEnv } from "./db.ts";

test("an explicit connection URL wins", () => {
  assert.equal(databaseUrl({ WE_THE_PEOPLE_DB: "postgresql://x" }, {}), "postgresql://x");
});

test("otherwise the URL is built from the repo's .env", () => {
  const path = join(mkdtempSync(join(tmpdir(), "wtp-")), ".env");
  writeFileSync(path, "# note\nPOSTGRES_PASSWORD=a=b&c\nPOSTGRES_PORT=6000\n\nIGNORED=\n");
  assert.equal(databaseUrl({}, rootEnv(path)), "postgresql://congress:a%3Db%26c@127.0.0.1:6000/congress");
});

test("the website reads through the read-only login when it is set up", () => {
  const root = { POSTGRES_PASSWORD: "owner", WEB_DB_PASSWORD: "reader" };
  assert.equal(databaseUrl({}, root), "postgresql://congress_web:reader@127.0.0.1:5435/congress");
});
