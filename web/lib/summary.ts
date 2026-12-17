const SHORT_ENOUGH = 500;

function paragraphs(text: string) {
  return text
    .replace(/<\/(p|li|h\d)>/gi, "\n\n")
    .replace(/<[^>]+>/g, "")
    .replace(/&nbsp;| /g, " ")
    .replace(/&amp;/g, "&")
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);
}

export function sameWords(a: string, b: string) {
  const words = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  return words(a) === words(b);
}

export function shorten(text: string, limit = 400) {
  if (text.length <= limit) return null;
  return `${text.slice(0, text.lastIndexOf(" ", limit)).replace(/[\s,;:.]+$/, "")}…`;
}

function isHeading(paragraph: string) {
  return paragraph.length < 250 && !paragraph.startsWith("- ") && !/[.:;]["”')]*$/.test(paragraph.replace(/\b(Act|Resolution)( of \d{4}|, \d{4})?\.$/, ""));
}

function leadsIntoList(paragraph: string, next: string | undefined) {
  return Boolean(next?.startsWith("- ")) || /[:,]$/.test(paragraph);
}

export function splitSummary(text: string): { lead: string[]; rest: string[] } {
  const all = paragraphs(text);
  const start = all.findIndex((p, i) => !isHeading(p) || all[i + 1]?.startsWith("- "));
  const body = start < 0 ? all : all.slice(start);
  if (body.join("").length <= SHORT_ENOUGH) return { lead: body, rest: [] };
  const end = leadsIntoList(body[0], body[1]) ? 2 : 1;
  return { lead: body.slice(0, end), rest: body.slice(end) };
}
