import type { Level } from "./people";

const CONGRESS_ONLY = ["/leaderboards", "/lobbying"];

export function levelHome(path: string, level: Level) {
  const section = `/${path.split("/")[1] ?? ""}`;
  if (level === "federal") return section === "/bills" ? "/" : section;
  return section === "/" || CONGRESS_ONLY.includes(section) ? "/bills" : section;
}
