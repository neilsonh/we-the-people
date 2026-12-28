import { Section } from "@/components/subpage";
import { longDate, plural } from "@/lib/format";
import { shorten } from "@/lib/summary";

type Slot = { aside?: React.ReactNode; content: React.ReactNode | null; missing?: string };

export const NOTHING = "No information yet";

export function BillLayout({
  back,
  header,
  steps,
  matching,
  does,
  sponsor,
  cosponsors,
  words,
  votes,
  lobbying,
  timeline,
  documents,
  footer,
}: {
  back: React.ReactNode;
  header: React.ReactNode;
  steps: [string, string | null][];
  matching: React.ReactNode;
  does: Slot;
  sponsor: Slot;
  cosponsors: Slot;
  words?: Slot;
  votes: Slot;
  lobbying?: Slot;
  timeline: Slot;
  documents: Slot;
  footer: React.ReactNode;
}) {
  const sections: [string, Slot | undefined][] = [
    ["What it does", does],
    ["Sponsor", sponsor],
    ["Cosponsors", cosponsors],
    ["In their own words", words],
    ["Votes", votes],
    ["Lobbying", lobbying],
    ["Timeline", timeline],
    ["Documents", documents],
  ];
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      {back}
      <header className="mt-5">{header}</header>
      <div className="mt-6 space-y-3">
        <Steps steps={steps} />
        {matching}
      </div>
      {sections.map(([title, slot]) =>
        !slot ? null : slot.content ? (
          <Section key={title} title={title} aside={slot.aside}>
            {slot.content}
          </Section>
        ) : (
          <section key={title} className="mt-10 flex items-baseline justify-between gap-4 border-b border-line pb-3">
            <h2 className="font-display text-[22px] font-semibold tracking-tight">{title}</h2>
            <p className="text-right text-[15px] text-ink-muted">{slot.missing ?? NOTHING}</p>
          </section>
        ),
      )}
      {footer}
    </main>
  );
}

export function Part({ title, missing = NOTHING, children }: { title: string; missing?: string; children: React.ReactNode | null }) {
  if (!children)
    return (
      <div className="flex items-baseline justify-between gap-4 border-b border-line pb-3">
        <h3 className={LABEL}>{title}</h3>
        <p className="text-right text-[15px] text-ink-muted">{missing}</p>
      </div>
    );
  return (
    <div>
      <h3 className={`mb-2 ${LABEL}`}>{title}</h3>
      {children}
    </div>
  );
}

function Steps({ steps }: { steps: [string, string | null][] }) {
  const last = steps.findLastIndex(([, date]) => date);
  return (
    <ol className="card grid gap-0 p-5" style={{ gridTemplateColumns: `repeat(${steps.length}, minmax(0, 1fr))` }}>
      {steps.map(([label, date], i) => (
        <li key={label} className="relative flex flex-col items-center text-center">
          {i > 0 && <span className={`absolute right-1/2 top-[7px] h-[2px] w-full ${i <= last ? "bg-ink" : "bg-fill"}`} aria-hidden />}
          <span className={`relative z-10 h-4 w-4 rounded-full border-2 ${date ? "border-ink bg-ink" : "border-ink-faint bg-surface"}`} />
          <span className={`mt-2 text-[12px] font-semibold leading-tight md:text-[13px] ${date ? "text-ink" : "text-ink-faint"}`}>{label}</span>
          <span className="tabular mt-0.5 text-[11px] text-ink-muted md:text-[12px]">{longDate(date) ?? "—"}</span>
        </li>
      ))}
    </ol>
  );
}

export const MORE = "press cursor-pointer list-none text-[14px] font-semibold";
export const LABEL = "text-[13px] font-semibold uppercase tracking-wide text-ink-muted";

export function More({ label, less = "Show less", children }: { label: string; less?: string; children: React.ReactNode }) {
  return (
    <details className="group">
      <summary className={MORE}>
        <span className="group-open:hidden">{label}</span>
        <span className="hidden group-open:inline">{less}</span>
      </summary>
      <div className="mt-3">{children}</div>
    </details>
  );
}

export function Dropdown({ show, hide, children }: { show: string; hide: string; children: React.ReactNode }) {
  return (
    <details className="card group overflow-hidden">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-5 py-4 text-[15px] font-semibold transition-colors duration-150 hover:bg-raised">
        <span className="group-open:hidden">{show}</span>
        <span className="hidden group-open:inline">{hide}</span>
        <span aria-hidden className="text-[20px] leading-none text-ink-faint transition-transform duration-200 group-open:rotate-90 motion-reduce:transition-none">
          ›
        </span>
      </summary>
      <div className="border-t border-line">{children}</div>
    </details>
  );
}

function Long({ text, limit, className }: { text: string; limit: number; className: string }) {
  const short = shorten(text, limit);
  if (!short) return <p className={`whitespace-pre-line ${className}`}>{text}</p>;
  return (
    <details className="group">
      <summary className={`cursor-pointer list-none whitespace-pre-line ${className}`}>
        <span className="group-open:hidden">
          {short} <span className="text-[14px] font-semibold">Show all</span>
        </span>
        <span className="hidden group-open:inline">{text}</span>
      </summary>
    </details>
  );
}

export function WhatItDoes({
  sentence,
  summary,
  source,
  fullText,
  children,
}: {
  sentence: string | null;
  summary: { lead: string[]; rest: string[] } | null;
  source: string | null;
  fullText: string | null;
  children?: React.ReactNode;
}) {
  return (
    <div className="card divide-y divide-line">
      {sentence && (
        <div className="p-5">
          <h3 className={`mb-2 ${LABEL}`}>Official title</h3>
          <Long text={sentence} limit={400} className="text-[17px] leading-relaxed" />
        </div>
      )}
      <div className="p-5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <h3 className={LABEL}>Summary</h3>
          {(summary || children) && source && <span className="text-[13px] text-ink-faint">{source}</span>}
        </div>
        {children ? (
          <div className="mt-2">{children}</div>
        ) : summary ? (
          <div className="mt-2 space-y-3 text-[15px] leading-relaxed">
            {summary.lead.map((p, i) => (
              <Long key={i} text={p} limit={900} className="" />
            ))}
            {summary.rest.length > 0 && (
              <More label="Read the full summary">
                <div className="space-y-3">
                  {summary.rest.map((p, i) => (
                    <p key={i} className="whitespace-pre-line">
                      {p}
                    </p>
                  ))}
                </div>
              </More>
            )}
          </div>
        ) : (
          <p className="mt-2 text-[15px] text-ink-muted">{NOTHING}</p>
        )}
        {fullText && (
          <a href={fullText} className="press mt-3 inline-block text-[14px] font-semibold">
            Read the full text ↗
          </a>
        )}
      </div>
    </div>
  );
}

export function Timeline({ actions }: { actions: { date: string | null; text: string; note?: string | null }[] }) {
  const list = (items: typeof actions) => (
    <ol className="space-y-3">
      {items.map((a, i) => (
        <li key={i} className="flex gap-4 text-[14px]">
          <span className="tabular w-24 shrink-0 text-ink-muted">{longDate(a.date)}</span>
          <span className="min-w-0 leading-snug">
            {a.text}
            {a.note && <span className="text-ink-faint"> · {a.note}</span>}
          </span>
        </li>
      ))}
    </ol>
  );
  return (
    <div className="card space-y-3 p-5">
      {list(actions.slice(0, 8))}
      {actions.length > 8 && (
        <More label={`Show ${plural(actions.length - 8, "earlier action")}`} less="Hide earlier actions">
          {list(actions.slice(8))}
        </More>
      )}
    </div>
  );
}

export function Documents({ files }: { files: { label: string; date: string | null; url: string | null }[] }) {
  return (
    <ul className="card divide-y divide-line overflow-hidden">
      {files.map((f, i) => (
        <li key={i}>
          <a href={f.url ?? undefined} className="flex items-center justify-between gap-3 px-5 py-3 text-[14px] transition-colors duration-150 hover:bg-raised">
            <span className="min-w-0 truncate">{f.label}</span>
            <span className="tabular shrink-0 text-[12px] text-ink-muted">
              {longDate(f.date)} {f.url ? "↗" : ""}
            </span>
          </a>
        </li>
      ))}
    </ul>
  );
}
