import type { Metadata } from "next";
import Link from "next/link";
import { shortDate } from "@/lib/format";
import { StatTile } from "@/components/stat-tile";
import { StateVotesBy } from "@/components/state-record";
import { anyone, Empty, member, Section, Subpage } from "@/components/subpage";
import { loadVotes, type VoteRow } from "@/lib/load-member";
import { count } from "@/lib/people";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string }>;
type Search = Promise<{ show?: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { person } = await anyone((await params).id);
  return { title: `${person.name} · Votes` };
}

const POSITIONS: Record<string, string> = { yea: "Yes", nay: "No", not_voting: "Missed", present: "Present", other: "Other" };

function broke(v: VoteRow) {
  return (v.position === "yea" || v.position === "nay") && (v.majority === "yea" || v.majority === "nay") && v.position !== v.majority;
}

function Position({ vote }: { vote: VoteRow }) {
  const missed = vote.position === "not_voting";
  return (
    <span
      className={`tabular inline-flex w-[68px] shrink-0 justify-center rounded-full py-1 text-[12px] font-semibold ${
        missed ? "border border-dashed border-ink-faint text-ink-faint" : vote.position === "yea" ? "bg-ink text-bg" : "border border-ink text-ink"
      }`}
    >
      {POSITIONS[vote.position] ?? vote.position}
    </span>
  );
}

const FILTERS = [
  ["", "All"],
  ["missed", "Missed"],
  ["broke", "Against party"],
] as const;

export default async function Votes({ params, searchParams }: { params: Params; searchParams: Search }) {
  const id = (await params).id;
  const show = (await searchParams).show ?? "";
  const page = await anyone(id);
  if (!page.federal) return <StateVotesBy person={page.person} show={show} />;
  const { person, bioguideId } = await member(id);
  const votes = await loadVotes(bioguideId);
  const missed = votes.filter((v) => v.position === "not_voting");
  const against = votes.filter(broke);
  const shown = show === "missed" ? missed : show === "broke" ? against : votes;
  return (
    <Subpage person={person} title="Votes">
      {votes.length === 0 ? (
        <div className="mt-8">
          <Empty>No roll call votes on record.</Empty>
        </div>
      ) : (
        <>
          <Section title={`Last ${count(votes.length)} roll calls`} aside={`Since ${shortDate(votes.at(-1)!.date)}, ${votes.at(-1)!.date.slice(0, 4)}`}>
            <div className="grid grid-cols-3 gap-3">
              <StatTile label="Voted" value={count(votes.length - missed.length)} />
              <StatTile label="Missed" value={count(missed.length)} href={`/people/${id}/votes?show=missed`} />
              <StatTile label="Against party" value={count(against.length)} href={`/people/${id}/votes?show=broke`} />
            </div>
          </Section>

          <Section title="Votes">
            <div className="mb-3 flex gap-2">
              {FILTERS.map(([value, label]) => (
                <Link
                  key={value}
                  href={value ? `/people/${id}/votes?show=${value}` : `/people/${id}/votes`}
                  scroll={false}
                  className={`press rounded-full px-3.5 py-1.5 text-[14px] font-medium ${show === value ? "bg-ink text-bg" : "bg-fill text-ink"}`}
                >
                  {label}
                </Link>
              ))}
            </div>
            {shown.length === 0 ? (
              <Empty>None in this stretch.</Empty>
            ) : (
              <ul className="card divide-y divide-line overflow-hidden">
                {shown.map((v) => (
                  <li key={v.id} className="flex items-start gap-3 px-4 py-3">
                    <Position vote={v} />
                    <div className="min-w-0 flex-1">
                      {v.billId ? (
                        <Link href={`/bills/${v.billId}`} className="line-clamp-2 text-[14px] font-medium leading-snug underline-offset-2 hover:underline">
                          {v.what ?? v.question}
                        </Link>
                      ) : (
                        <p className="line-clamp-2 text-[14px] font-medium leading-snug">{v.what ?? v.question}</p>
                      )}
                      <p className="tabular mt-0.5 text-[12px] text-ink-muted">
                        {[shortDate(v.date), v.what ? v.question : null, v.result, `${v.yea}–${v.nay}`].filter(Boolean).join(" · ")}
                      </p>
                      {broke(v) && <p className="mt-1 text-[12px] font-semibold text-ink">Against their party</p>}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </>
      )}
    </Subpage>
  );
}
