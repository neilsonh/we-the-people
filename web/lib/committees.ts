const PREFIX = /^(?:(?:Senate|House) (?:Select |Special |Permanent Select )?Committee on (?:the )?|House (?=Select )|Joint Committee on (?:the )?|Joint Committee of Congress on the )/;

export function committeeName(name: string) {
  return name.replace(PREFIX, "");
}

export function committeeRole(title: string | null, side?: string | null) {
  if (!title) return null;
  if (/^(chair|chairman|chairwoman)$/i.test(title)) return "Chair";
  if (/^ranking member$/i.test(title)) return "Top minority member";
  if (/^vice/i.test(title)) return side === "minority" ? "Top minority member" : "Vice chair";
  if (/^ex officio$/i.test(title)) return "Ex officio";
  return title;
}
