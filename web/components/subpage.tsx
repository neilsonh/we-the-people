import Link from "next/link";
import { notFound } from "next/navigation";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { loadPerson } from "@/lib/load-people";
import { officeLabel, type Person } from "@/lib/people";

export async function anyone(id: string) {
  const page = await loadPerson(id);
  if (!page) notFound();
  return page;
}

export async function member(id: string) {
  const page = await loadPerson(id);
  if (!page?.federal) notFound();
  return { person: page.person, bioguideId: page.federal.bioguideId };
}

export function Subpage({ person, title, children }: { person: Person; title: string; children: React.ReactNode }) {
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pb-20 md:pt-8">
      <Link
        href={`/people/${person.personId}`}
        className="press inline-flex items-center gap-1 text-[15px] font-medium text-ink-muted hover:text-ink"
      >
        <span aria-hidden className="text-[20px] leading-none">‹</span> {person.name}
      </Link>
      <header className="mt-5 flex items-center gap-4">
        <PersonPhoto name={person.name} photos={person.photos} party={person.party} size={56} />
        <div className="min-w-0">
          <h1 className="font-display text-[28px] font-bold leading-tight tracking-tight md:text-[34px]">{title}</h1>
          <p className="truncate text-[15px] text-ink-muted">
            <span className={`font-medium ${PARTY_TEXT[person.party]}`}>{person.name}</span> · {officeLabel(person)}
          </p>
        </div>
      </header>
      {children}
    </main>
  );
}

export function Section({ title, aside, children }: { title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="mt-10">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="font-display text-[22px] font-semibold tracking-tight">{title}</h2>
        {aside && <div className="tabular text-[13px] text-ink-faint">{aside}</div>}
      </div>
      <div className="mt-4">{children}</div>
    </section>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="card px-5 py-8 text-center text-[15px] text-ink-muted">{children}</p>;
}
