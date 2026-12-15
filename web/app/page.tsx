import { MemberBrowser } from "@/components/member-browser";
import { loadMembers } from "@/lib/load-members";

export const dynamic = "force-dynamic";

export default async function Home() {
  let members;
  try {
    members = await loadMembers();
  } catch {
    return (
      <main className="mx-auto max-w-2xl px-6 py-24">
        <h1 className="text-2xl font-semibold tracking-tight">No data yet</h1>
        <p className="mt-3 leading-relaxed text-ink-muted">
          Start the database with <code className="text-ink">docker compose up -d</code> and run the collector, or set{" "}
          <code className="text-ink">WE_THE_PEOPLE_DB</code> to a Postgres connection URL.
        </p>
      </main>
    );
  }
  return <MemberBrowser members={members} />;
}
