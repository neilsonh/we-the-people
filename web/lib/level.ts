import { cookies } from "next/headers";
import type { Level } from "./people";

export async function currentLevel(): Promise<Level> {
  return (await cookies()).get("level")?.value === "state" ? "state" : "federal";
}
