import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import pg from "pg";

pg.types.setTypeParser(pg.types.builtins.INT8, (value) => Number(value));
pg.types.setTypeParser(pg.types.builtins.NUMERIC, (value) => Number(value));

export const WEB_READER = "congress_web";

export function rootEnv(path = join(process.cwd(), "..", ".env")): Record<string, string> {
  if (!existsSync(path)) return {};
  return Object.fromEntries(
    readFileSync(path, "utf8")
      .split("\n")
      .filter((line) => line.includes("="))
      .map((line) => [line.slice(0, line.indexOf("=")).trim(), line.slice(line.indexOf("=") + 1).trim()])
      .filter(([key, value]) => key && value),
  );
}

export function databaseUrl(env: Record<string, string | undefined> = process.env, root = rootEnv()) {
  if (env.WE_THE_PEOPLE_DB) return env.WE_THE_PEOPLE_DB;
  const reader = Boolean(root.WEB_DB_PASSWORD);
  const user = reader ? WEB_READER : (root.POSTGRES_USER ?? "congress");
  const password = reader ? root.WEB_DB_PASSWORD : (root.POSTGRES_PASSWORD ?? "");
  const name = root.POSTGRES_DB ?? "congress";
  const port = root.POSTGRES_PORT ?? "5435";
  return `postgresql://${user}:${encodeURIComponent(password)}@127.0.0.1:${port}/${name}`;
}

const globalPool = globalThis as unknown as { weThePeoplePool?: pg.Pool };

export function database() {
  globalPool.weThePeoplePool ??= new pg.Pool({ connectionString: databaseUrl(), max: 5 });
  return globalPool.weThePeoplePool;
}
