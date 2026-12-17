export type Party = "D" | "R" | "I" | "O";
export type Level = "federal" | "state";

export type Person = {
  personId: string;
  name: string;
  level: Level;
  chamber: string;
  state: string;
  district: string | null;
  party: Party;
  partyName: string;
  title: string | null;
  photos: string[];
};

export const PARTIES: Party[] = ["R", "D", "I", "O"];

export const PARTY_NAMES: Record<Party, string> = {
  D: "Democrat",
  R: "Republican",
  I: "Independent",
  O: "Other",
};

export const PARTY_PLURALS: Record<Party, string> = {
  D: "Democrats",
  R: "Republicans",
  I: "Independents",
  O: "Other",
};

export const STATE_NAMES: Record<string, string> = {
  AL: "Alabama",
  AK: "Alaska",
  AZ: "Arizona",
  AR: "Arkansas",
  CA: "California",
  CO: "Colorado",
  CT: "Connecticut",
  DE: "Delaware",
  DC: "District of Columbia",
  FL: "Florida",
  GA: "Georgia",
  HI: "Hawaii",
  ID: "Idaho",
  IL: "Illinois",
  IN: "Indiana",
  IA: "Iowa",
  KS: "Kansas",
  KY: "Kentucky",
  LA: "Louisiana",
  ME: "Maine",
  MD: "Maryland",
  MA: "Massachusetts",
  MI: "Michigan",
  MN: "Minnesota",
  MS: "Mississippi",
  MO: "Missouri",
  MT: "Montana",
  NE: "Nebraska",
  NV: "Nevada",
  NH: "New Hampshire",
  NJ: "New Jersey",
  NM: "New Mexico",
  NY: "New York",
  NC: "North Carolina",
  ND: "North Dakota",
  OH: "Ohio",
  OK: "Oklahoma",
  OR: "Oregon",
  PA: "Pennsylvania",
  PR: "Puerto Rico",
  RI: "Rhode Island",
  SC: "South Carolina",
  SD: "South Dakota",
  TN: "Tennessee",
  TX: "Texas",
  UT: "Utah",
  VT: "Vermont",
  VA: "Virginia",
  WA: "Washington",
  WV: "West Virginia",
  WI: "Wisconsin",
  WY: "Wyoming",
  AS: "American Samoa",
  GU: "Guam",
  MP: "Northern Mariana Islands",
  VI: "U.S. Virgin Islands",
};

const LOWER_NAMES: Record<string, string> = {
  CA: "Assembly",
  NV: "Assembly",
  NY: "Assembly",
  WI: "Assembly",
  NJ: "General Assembly",
  MD: "House of Delegates",
  VA: "House of Delegates",
  WV: "House of Delegates",
};

export function partyCode(level: Level, party: string | null): Party {
  const value = (party ?? "").trim();
  if (level === "federal") return value === "D" || value === "R" || value === "I" ? value : "O";
  if (value.startsWith("Democratic")) return "D";
  if (value.startsWith("Republican")) return "R";
  if (value === "Independent") return "I";
  return "O";
}

export function partyName(level: Level, party: string | null) {
  if (level === "federal") return PARTY_NAMES[partyCode(level, party)];
  return (party ?? "").trim() || "No party listed";
}

export function chamberName(person: Pick<Person, "level" | "chamber" | "state" | "title">) {
  if (person.level === "federal") return person.chamber === "senate" ? "U.S. Senate" : "U.S. House";
  if (person.chamber === "executive") return person.title ? titleCase(person.title) : "Statewide office";
  if (person.chamber === "legislature") return person.state === "DC" ? "Council" : "Legislature";
  if (person.chamber === "upper") return "State Senate";
  return `State ${LOWER_NAMES[person.state] ?? "House"}`;
}

export function stateChamber(state: string, chamber: string) {
  if (chamber === "upper") return "Senate";
  if (chamber === "lower") return LOWER_NAMES[state] ?? "House";
  if (state === "DC") return "Council";
  return state === "NE" ? "Legislature" : "Both chambers together";
}

export function seatLabel(person: Pick<Person, "level" | "chamber" | "state" | "district">) {
  const state = STATE_NAMES[person.state] ?? person.state;
  if (person.level === "federal") {
    if (person.chamber === "senate" || person.district === null) return state;
    return person.district === "0" ? `${state} at-large` : `${state} ${ordinal(Number(person.district))}`;
  }
  if (person.chamber === "executive" || !person.district) return state;
  return /^\d+$/.test(person.district) ? `${state} District ${person.district}` : `${state} ${person.district}`;
}

export function officeLabel(person: Pick<Person, "level" | "chamber" | "state" | "district" | "title">) {
  if (person.level === "state" && person.chamber === "executive") {
    return `${chamberName(person)} of ${STATE_NAMES[person.state] ?? person.state}`;
  }
  return `${chamberName(person)} · ${seatLabel(person)}`;
}

export function titleCase(title: string) {
  return title
    .split(" ")
    .map((word, i) => (i > 0 && /^(of|the|and|for)$/i.test(word) ? word.toLowerCase() : word))
    .join(" ");
}

export function ordinal(n: number) {
  const tens = n % 100;
  if (tens >= 11 && tens <= 13) return `${n}th`;
  const suffix: Record<number, string> = { 1: "st", 2: "nd", 3: "rd" };
  return `${n}${suffix[n % 10] ?? "th"}`;
}

export function initials(name: string) {
  const parts = name
    .split(/\s+/)
    .filter((part) => /^[A-Za-zÀ-ÿ]/.test(part) && !/\.$/.test(part) && !/^(Jr|Sr|II|III|IV)\.?,?$/.test(part));
  const first = parts[0]?.[0] ?? "";
  const last = parts.length > 1 ? (parts.at(-1)?.[0] ?? "") : "";
  return (first + last).toUpperCase();
}

export function federalPhotos(photo: string | null, official: string | null) {
  return [photo ? photo.replace("/450x550/", "/225x275/") : null, official].filter((url): url is string =>
    Boolean(url),
  );
}

export function percent(value: number | null | undefined, digits = 1) {
  return value === null || value === undefined ? null : `${value.toFixed(digits)}%`;
}

export function compactMoney(value: number | null | undefined) {
  if (value === null || value === undefined) return null;
  const sign = value < 0 ? "−" : "";
  const abs = Math.abs(value);
  if (abs >= 1e9) return `${sign}$${shorten(abs / 1e9)}B`;
  if (abs >= 1e6) return `${sign}$${shorten(abs / 1e6)}M`;
  if (abs >= 1e3) return `${sign}$${shorten(abs / 1e3)}K`;
  return `${sign}$${Math.round(abs)}`;
}

function shorten(value: number) {
  return value >= 100 ? Math.round(value).toString() : value.toFixed(1).replace(/\.0$/, "");
}

export function count(value: number | null | undefined) {
  return value === null || value === undefined ? null : value.toLocaleString("en-US");
}

export function yearsSince(date: string | null, today = new Date()) {
  if (!date) return null;
  const start = new Date(`${date}T00:00:00Z`);
  const years = (today.getTime() - start.getTime()) / (365.25 * 24 * 3600 * 1000);
  return Math.max(0, Math.floor(years));
}

const BILL_TYPES: Record<string, string> = {
  hr: "H.R.",
  s: "S.",
  hres: "H.Res.",
  sres: "S.Res.",
  hjres: "H.J.Res.",
  sjres: "S.J.Res.",
  hconres: "H.Con.Res.",
  sconres: "S.Con.Res.",
};

export function billLabel(type: string, number: number) {
  return `${BILL_TYPES[type] ?? type.toUpperCase()} ${number}`;
}
