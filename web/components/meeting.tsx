import Link from "next/link";
import { committeeName } from "@/lib/committees";
import { clock, plural } from "@/lib/format";
import type { Meeting } from "@/lib/load-now";

export function MeetingItem({ meeting, showCommittee = true }: { meeting: Meeting; showCommittee?: boolean }) {
  const committee = meeting.committees[0];
  return (
    <li className="px-5 py-3.5">
      <p className="tabular text-[12px] font-semibold text-ink-muted">
        {clock(meeting.date)}
        {meeting.closed ? " · Closed to the public" : ""}
      </p>
      <p className="mt-1 line-clamp-3 text-[15px] font-medium leading-snug">{meeting.title}</p>
      {showCommittee && committee && (
        <Link href={`/committees/${committee.id}`} className="mt-1 inline-block text-[13px] text-ink-muted underline decoration-line underline-offset-4 hover:decoration-ink">
          {meeting.chamber === "senate" ? "Senate " : meeting.chamber === "house" ? "House " : ""}
          {committee.name.split(": ").map(committeeName).join(": ")}
        </Link>
      )}
      {meeting.bills.length > 0 && (
        <details className="group mt-1.5">
          <summary className="press cursor-pointer list-none text-[13px] font-semibold">{plural(meeting.bills.length, "bill")} on the agenda</summary>
          <ul className="mt-1.5 space-y-1.5">
            {meeting.bills.map((b) => (
              <li key={b.id}>
                <Link href={`/bills/${b.id}`} className="line-clamp-2 text-[14px] leading-snug underline-offset-2 hover:underline">
                  {b.title}
                </Link>
              </li>
            ))}
          </ul>
        </details>
      )}
    </li>
  );
}
