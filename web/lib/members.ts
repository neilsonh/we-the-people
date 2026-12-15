export type Party = "D" | "R" | "I";
export type Chamber = "senate" | "house";

export type Member = {
  id: string;
  name: string;
  lastName: string;
  party: Party;
  state: string;
  district: number | null;
  chamber: Chamber;
  photo: string | null;
  officialPhoto: string | null;
};

export const PARTY_NAMES: Record<Party, string> = { D: "Democrat", R: "Republican", I: "Independent" };

export function seatLabel(member: Pick<Member, "state" | "district" | "chamber">) {
  if (member.chamber === "senate" || member.district === null) return member.state;
  return member.district === 0 ? `${member.state} at-large` : `${member.state}-${member.district}`;
}

export function smallPhoto(url: string | null) {
  return url ? url.replace("/450x550/", "/225x275/") : null;
}

export function photoChoices(member: Pick<Member, "photo" | "officialPhoto">) {
  return [smallPhoto(member.photo), member.officialPhoto].filter((url): url is string => Boolean(url));
}

export function initials(name: string) {
  const parts = name.split(/\s+/).filter((part) => /^[A-Za-z]/.test(part) && !/\.$/.test(part) && !/^(II|III|IV)$/.test(part));
  const first = parts[0]?.[0] ?? "";
  const last = parts.at(-1)?.[0] ?? "";
  return (first + (parts.length > 1 ? last : "")).toUpperCase();
}

export function sortMembers(members: Member[]) {
  return [...members].sort(
    (a, b) =>
      a.state.localeCompare(b.state) ||
      (a.district ?? 0) - (b.district ?? 0) ||
      a.lastName.localeCompare(b.lastName),
  );
}

export function matches(member: Member, filter: { state: string; party: Party | ""; query: string }) {
  if (filter.state && member.state !== filter.state) return false;
  if (filter.party && member.party !== filter.party) return false;
  const query = filter.query.trim().toLowerCase();
  return !query || member.name.toLowerCase().includes(query);
}
