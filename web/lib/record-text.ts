export type ReportSection = { heading: string; paragraphs: string[] };

const SMALL_WORDS = /^(and|for|of|the|to|in|on|a|an|by|or)$/;

function sentenceCase(heading: string) {
  return heading
    .toLowerCase()
    .split(" ")
    .map((word, i) => (i > 0 && SMALL_WORDS.test(word) ? word : word.charAt(0).toUpperCase() + word.slice(1)))
    .join(" ");
}

function isHeading(line: string) {
  const text = line.trim();
  return text.length > 5 && line.search(/\S/) >= 8 && /[A-Z]{3}/.test(text) && /^[A-Z][A-Z ,'’\-()&]+$/.test(text);
}

function clean(text: string) {
  return text.replace(/\\\d+\\/g, "").replace(/-{5,}/g, "").replace(/``|''/g, '"').replace(/\s+/g, " ").trim();
}

export function reportSections(text: string): ReportSection[] {
  const sections: ReportSection[] = [];
  let current: ReportSection | null = null;
  let paragraph: string[] = [];
  const flush = () => {
    const raw = paragraph.join(" ");
    if (current && raw && !/^\\\d+\\/.test(raw)) current.paragraphs.push(clean(raw));
    paragraph = [];
  };
  for (const line of text.split("\n")) {
    if (isHeading(line)) {
      flush();
      current = { heading: sentenceCase(line.trim()), paragraphs: [] };
      sections.push(current);
      continue;
    }
    if (!current) continue;
    if (!line.trim()) {
      flush();
      continue;
    }
    if (/^ {4}\S/.test(line)) flush();
    paragraph.push(line.trim());
  }
  flush();
  return sections.filter((s) => s.paragraphs.length > 0);
}

export function reportWhy(text: string): ReportSection[] {
  return reportSections(text)
    .filter((s) => /purpose|background|need for|summary/i.test(s.heading) && !/section-by-section/i.test(s.heading))
    .slice(0, 2);
}

const SPEAKER = /^(Mr|Ms|Mrs|Madam)\.? [A-Z][A-Za-z'’-]+( of [A-Za-z ]+)?\. (Mr|Madam)\.? (President|Speaker)/;

export function statementParagraphs(text: string, billLabel?: string): string[] {
  const body = text.includes("[www.gpo.gov]") ? text.slice(text.indexOf("[www.gpo.gov]") + 13) : text;
  const paragraphs: string[] = [];
  let current: string[] = [];
  const flush = () => {
    if (current.length) paragraphs.push(clean(current.join(" ")));
    current = [];
  };
  for (const line of body.split("\n")) {
    if (/^\s*_{5,}/.test(line) || /^\s*-{5,}/.test(line)) {
      flush();
      paragraphs.push("");
      continue;
    }
    if (!line.trim()) {
      flush();
      continue;
    }
    if (/^ {2}\S/.test(line)) flush();
    current.push(line.trim());
  }
  flush();
  const mention = billLabel ? paragraphs.findIndex((p) => p.includes(billLabel)) : -1;
  const from = Math.max(0, mention);
  let start = paragraphs.findIndex((p, i) => i >= from && SPEAKER.test(p));
  if (start < 0) start = paragraphs.findIndex((p) => SPEAKER.test(p));
  if (start < 0) return paragraphs.filter(Boolean).slice(0, 12);
  const out: string[] = [];
  for (const p of paragraphs.slice(start)) {
    if (!p) break;
    if (out.length && SPEAKER.test(p) && !p.startsWith(paragraphs[start].split(".")[0])) break;
    out.push(p);
  }
  return out;
}

export function textUrl(url: string | null) {
  if (!url) return null;
  return url.replace(/\/xml\/([^/]+)\.xml$/, "/html/$1.htm");
}
