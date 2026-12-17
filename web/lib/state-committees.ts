const PREFIX = "ocd-organization/";
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

const SPELLINGS: [RegExp, string][] = [
  [/^(ex[- ]?officio|exoficio|esoficio)$/, "ex officio"],
  [/^vice[-= ]?chair$/, "vice chair"],
  [/^vice[-= ]?president(e|a)?$/, "vicepresident$1"],
  [/^co chair$/, "co-chair"],
];

const KNOWN = /chair|president|secretar|clerk|treasurer|ranking|spokes|whip|lead|ex officio|advisory|alternate|designee|interim|ad hoc|portavoz/;

export function slugOf(id: string) {
  return id.replace(PREFIX, "");
}

export function stateCommitteeId(slug: string) {
  return UUID.test(slug) ? `${PREFIX}${slug}` : null;
}

export function stateRole(raw: string) {
  const role = SPELLINGS.reduce((text, [pattern, spelling]) => text.replace(pattern, spelling), raw.trim().toLowerCase());
  if (!KNOWN.test(role)) return null;
  const label = role.replace(/\b(democratic|republican)\b/g, (word) => word[0].toUpperCase() + word.slice(1));
  return label[0].toUpperCase() + label.slice(1);
}

export function roleOrder(role: string | null) {
  if (!role) return 9;
  if (/^((senior |lead )?(co-)?chair|president[ea]?)\b/i.test(role)) return 0;
  if (/^(democratic|republican) chair$/i.test(role)) return 1;
  if (/vice|ranking|spokes|portavoz|lead/i.test(role)) return 2;
  if (/secretar|clerk|treasurer|whip|chair/i.test(role)) return 3;
  return 5;
}
