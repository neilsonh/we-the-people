import type { Metadata } from "next";
import Link from "next/link";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { Empty } from "@/components/subpage";
import { BOARDS, boardId, boardsIn, GROUPS, loadLeaderboard, type BoardId, type GroupId } from "@/lib/load-leaderboard";
import { STATE_NAMES } from "@/lib/people";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Leaderboards" };

type Search = Promise<{ board?: string; chamber?: string; all?: string }>;

const CHAMBERS = [
  ["", "Both"],
  ["senate", "Senate"],
  ["house", "House"],
] as const;

const SHOWN = 25;

function href(board: BoardId, chamber: string, all = false) {
  const params = new URLSearchParams({ board, ...(chamber && { chamber }), ...(all && { all: "1" }) });
  return `/leaderboards?${params}`;
}

function Chip({ to, on, children }: { to: string; on: boolean; children: React.ReactNode }) {
  return (
    <Link
      href={to}
      scroll={false}
      aria-current={on ? "true" : undefined}
      className={`press shrink-0 rounded-full px-3.5 py-1.5 text-[13px] md:px-4 md:py-2 md:text-[14px] font-medium ${on ? "bg-ink text-bg" : "bg-fill text-ink hover:bg-ink/10"}`}
    >
      {children}
    </Link>
  );
}

export default async function Leaderboards({ searchParams }: { searchParams: Search }) {
  const params = await searchParams;
  const id = boardId(params.board);
  const chamber = params.chamber === "senate" || params.chamber === "house" ? params.chamber : "";
  const board = BOARDS[id];
  const { places, total } = await loadLeaderboard(id, chamber, params.all ? 600 : SHOWN);
  const most = Math.max(...places.map((p) => p.score), 0);
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-6 md:px-8 md:pb-20 md:pt-10">
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">Leaderboards</h1>
      <nav aria-label="Topics" className="mt-5 grid grid-cols-4 gap-1 rounded-full bg-fill p-1">
        {(Object.keys(GROUPS) as GroupId[]).map((g) => (
          <Link
            key={g}
            href={href(boardsIn(g)[0], chamber)}
            scroll={false}
            aria-current={g === board.group ? "true" : undefined}
            className={`press rounded-full py-2 text-center text-[14px] font-semibold md:text-[16px] ${g === board.group ? "bg-surface text-ink shadow-sm" : "text-ink-muted hover:text-ink"}`}
          >
            {GROUPS[g]}
          </Link>
        ))}
      </nav>
      <div className="mt-4 flex flex-wrap gap-2">
        {boardsIn(board.group).map((b) => (
          <Chip key={b} to={href(b, chamber)} on={b === id}>
            {BOARDS[b].label}
          </Chip>
        ))}
      </div>

      <div className="mt-8 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-[22px] font-semibold tracking-tight">{board.title}</h2>
        <div className="flex gap-1.5">
          {CHAMBERS.map(([value, label]) => (
            <Link
              key={label}
              href={href(id, value)}
              scroll={false}
              aria-current={chamber === value ? "true" : undefined}
              className={`press rounded-full px-3 py-1 text-[13px] font-medium ${chamber === value ? "border border-ink text-ink" : "border border-transparent text-ink-muted hover:text-ink"}`}
            >
              {label}
            </Link>
          ))}
        </div>
      </div>
      <p className="mt-2 max-w-2xl text-[14px] leading-relaxed text-ink-muted">{board.note}</p>

      {places.length === 0 ? (
        <div className="mt-5">
          <Empty>No one to rank yet.</Empty>
        </div>
      ) : (
        <ol className="card mt-5 divide-y divide-line overflow-hidden">
          {places.map((p) => (
            <li key={p.personId}>
              <Link
                href={`/people/${p.personId}${board.sub ? `/${board.sub}` : ""}`}
                className="flex items-center gap-3 px-4 py-3 transition-colors duration-150 hover:bg-raised md:gap-4 md:px-5"
              >
                <span className="tabular w-7 shrink-0 text-right text-[15px] font-semibold text-ink-faint">{p.rank}</span>
                <PersonPhoto name={p.name} photos={p.photos} party={p.party} size={44} />
                <div className="min-w-0 flex-1">
                  <p className="text-[15px] font-semibold leading-tight">{p.name}</p>
                  <p className="mt-0.5 text-[12px] leading-snug text-ink-muted">
                    <span className={`font-medium ${PARTY_TEXT[p.party]}`}>{p.party}</span> · {p.chamber === "senate" ? "Senate" : "House"}, {STATE_NAMES[p.state] ?? p.state}
                  </p>
                  <p className="tabular mt-0.5 text-[12px] leading-snug text-ink-muted md:hidden">{p.detail}</p>
                  {!("plain" in board) && (
                    <div className="mt-2 h-1 rounded-full bg-fill" aria-hidden>
                      <div className="h-full rounded-full bg-ink" style={{ width: `${most > 0 ? Math.max(0, (p.score / most) * 100) : 0}%` }} />
                    </div>
                  )}
                </div>
                <div className="tabular max-w-28 shrink-0 text-right md:w-48 md:max-w-none">
                  <p className="text-[15px] font-semibold leading-tight md:text-[17px]">{p.value}</p>
                  <p className="hidden text-[12px] leading-snug text-ink-muted md:block">{p.detail}</p>
                </div>
              </Link>
            </li>
          ))}
        </ol>
      )}
      {places.length < total && (
        <div className="mt-5 flex justify-center">
          <Link href={href(id, chamber, true)} scroll={false} className="press rounded-full bg-surface px-5 py-2.5 text-[14px] font-medium">
            Show all {total.toLocaleString("en-US")}
          </Link>
        </div>
      )}
    </main>
  );
}
