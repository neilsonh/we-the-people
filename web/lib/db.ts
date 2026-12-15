import { homedir } from "node:os";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";

export function databasePath() {
  return join(process.env.WE_THE_PEOPLE_DATA || join(homedir(), ".we-the-people"), "congress.db");
}

export function openDatabase() {
  return new DatabaseSync(databasePath(), { readOnly: true });
}
