import Link from "next/link";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import { StateSelect } from "@/components/state-select";
import { Empty } from "@/components/subpage";
import { loadStateLeaderboard, STATE_BOARDS, stateBoardId, type StateBoardId } from "@/lib/load-state-leaderboard";
import { stateChamber, STATE_NAMES } from "@/lib/people";

const CHAMBERS = [
  ["", "Both"],
  ["upper", "Senate"],
  ["lower", "House"],
] as const;

const SHOWN = 25;

function href(board: StateBoardId, chamber: string, state: string, all = false) {
  const params = new URLSearchParams({ board, ...(chamber && { chamber }), ...(state && { state }), ...(all && { all: "1" }) });
  return `/leaderboards?${params}`;
}

export async function StateLeaderboards({ params }: { params: { board?: string; chamber?: string; state?: string; all?: string } }) {
  const id = stateBoardId(params.board);
  const chamber = params.chamber === "upper" || params.chamber === "lower" ? params.chamber : "";
  const state = params.state && Object.hasOwn(STATE_NAMES, params.state) ? params.state : "";
  const board = STATE_BOARDS[id];
  const { places, total, most } = await loadStateLeaderboard(id, chamber, state, params.all ? 1000 : SHOWN);
  return (
    <>
      <h1 className="font-display text-[34px] font-bold leading-tight tracking-tight md:text-[40px]">Leaderboards</h1>
      <div className="mt-5 flex flex-wrap gap-2">
        {(Object.keys(STATE_BOARDS) as StateBoardId[]).map((b) => (
          <Link
            key={b}
            href={href(b, chamber, state)}
            scroll={false}
            aria-current={b === id ? "true" : undefined}
            className={`press shrink-0 rounded-full px-3.5 py-1.5 text-[13px] font-medium md:px-4 md:py-2 md:text-[14px] ${b === id ? "bg-ink text-bg" : "bg-fill text-ink hover:bg-ink/10"}`}
          >
            {STATE_BOARDS[b].label}
          </Link>
        ))}
      </div>

      <div className="mt-8 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-[22px] font-semibold tracking-tight">{board.title}</h2>
        <div className="flex items-center gap-1.5">
          <StateSelect state={state} base={href(id, chamber, "")} />
          {CHAMBERS.map(([value, label]) => (
            <Link
              key={label}
              href={href(id, value, state)}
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
      <p className="mt-2 text-[14px] font-medium">
        {state ? `Ranked within ${STATE_NAMES[state]}.` : "Ranked across every state. Legislatures meet for very different lengths of time, so pick a state for a fair comparison."}
      </p>

      {places.length === 0 ? (
        <div className="mt-5">
          <Empty>{state ? `No one from ${STATE_NAMES[state]} is on this list.` : "No one to rank yet."}</Empty>
        </div>
      ) : (
        <ol className="card mt-5 divide-y divide-line overflow-hidden">
          {places.map((p) => (
            <li key={p.personId}>
              <Link href={`/people/${p.personId}/${board.sub}`} className="flex items-center gap-3 px-4 py-3 transition-colors duration-150 hover:bg-raised md:gap-4 md:px-5">
                <span className="tabular w-7 shrink-0 text-right text-[15px] font-semibold text-ink-faint">{p.rank}</span>
                <PersonPhoto name={p.name} photos={p.photos} party={p.party} size={44} />
                <div className="min-w-0 flex-1">
                  <p className="text-[15px] font-semibold leading-tight">{p.name}</p>
                  <p className="mt-0.5 text-[12px] leading-snug text-ink-muted">
                    <span className={`font-medium ${PARTY_TEXT[p.party]}`}>{p.party}</span> · {stateChamber(p.state, p.chamber)}, {STATE_NAMES[p.state] ?? p.state}
                  </p>
                  <p className="tabular mt-0.5 text-[12px] leading-snug text-ink-muted md:hidden">{p.detail}</p>
                  <div className="mt-2 h-1 rounded-full bg-fill" aria-hidden>
                    <div className="h-full rounded-full bg-ink" style={{ width: `${most > 0 ? Math.max(0, (p.score / most) * 100) : 0}%` }} />
                  </div>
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
          <Link href={href(id, chamber, state, true)} scroll={false} className="press rounded-full bg-surface px-5 py-2.5 text-[14px] font-medium">
            Show all {total.toLocaleString("en-US")}
          </Link>
        </div>
      )}
    </>
  );
}
