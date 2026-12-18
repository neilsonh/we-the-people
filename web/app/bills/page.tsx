import type { Metadata } from "next";
import { LevelSync } from "@/components/level";
import { BillStatePicker, StateBillList } from "@/components/state-bills";
import { STATE_NAMES } from "@/lib/people";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "State bills" };

type Search = Promise<Record<string, string | string[] | undefined>>;

export default async function StateBills({ searchParams }: { searchParams: Search }) {
  const { state, session, show } = await searchParams;
  const chosen = typeof state === "string" && STATE_NAMES[state.toUpperCase()] ? state.toUpperCase() : "";
  return (
    <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
      <LevelSync level="state" />
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">
        {chosen ? `Bills in ${STATE_NAMES[chosen]}` : "Bills in the states"}
      </h1>
      <p className="mt-1 max-w-2xl text-[15px] leading-relaxed text-ink-muted">
        Every state has its own legislature that writes its own laws. Most work like Congress: a bill has to pass both chambers and then goes to the governor.
      </p>
      {chosen ? (
        <StateBillList state={chosen} session={typeof session === "string" ? session : ""} show={typeof show === "string" ? show : ""} />
      ) : (
        <BillStatePicker />
      )}
    </main>
  );
}
