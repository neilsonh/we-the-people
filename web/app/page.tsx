import { MemberBrowser } from "@/components/member-browser";
import { databasePath } from "@/lib/db";
import { loadMembers } from "@/lib/load-members";

export const dynamic = "force-dynamic";

export default function Home() {
  let members;
  try {
    members = loadMembers();
  } catch {
    return (
      <main className="mx-auto max-w-2xl px-6 py-24">
        <h1 className="text-2xl font-semibold tracking-tight">No data yet</h1>
        <p className="mt-3 leading-relaxed text-ink-muted">
          The page reads <code className="text-ink">{databasePath()}</code>. Run the collector first (see the README),
          or set <code className="text-ink">WE_THE_PEOPLE_DATA</code> to the folder that holds congress.db.
        </p>
      </main>
    );
  }
  return <MemberBrowser members={members} />;
}
