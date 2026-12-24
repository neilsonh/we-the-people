import type { Level } from "./people";

export function levelHome(path: string, level: Level) {
  const section = `/${path.split("/")[1] ?? ""}`;
  if (level === "federal") return section === "/bills" ? "/" : section;
  return section === "/lobbying" || section === "/rules" ? "/" : section;
}
