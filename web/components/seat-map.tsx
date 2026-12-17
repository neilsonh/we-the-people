import Link from "next/link";
import { useId } from "react";
import type { SeatShape } from "@/lib/load-shape";
import type { Party } from "@/lib/people";

const FILL: Record<Party, string> = { R: "var(--color-rep)", D: "var(--color-dem)", I: "var(--color-ind)", O: "var(--color-oth)" };

export function SeatMap({ shape, party, label }: { shape: SeatShape; party: Party; label: string }) {
  const color = FILL[party];
  const senate = shape.seat === null;
  const fade = `fade-${useId().replace(/:/g, "")}`;
  return (
    <Link href="/map" aria-label={`Map of ${label}`} className="press block h-full w-full">
      <svg viewBox={shape.viewBox} className="h-full w-full" preserveAspectRatio="xMidYMid meet" role="img">
        <title>{label}</title>
        <defs>
          <radialGradient id={`${fade}-g`}>
            <stop offset="0.8" stopColor="white" />
            <stop offset="1" stopColor="black" />
          </radialGradient>
          <mask id={fade} maskContentUnits="objectBoundingBox">
            <rect width="1" height="1" fill={`url(#${fade}-g)`} />
          </mask>
        </defs>
        <g mask={`url(#${fade})`}>
          {shape.neighbors.map((d, i) => (
            <path key={i} d={d} fill="var(--color-fill)" stroke="var(--color-ink-faint)" strokeWidth={shape.stroke * 0.9} strokeLinejoin="round" />
          ))}
        </g>
        <path
          d={shape.state}
          fill={senate ? color : "var(--color-surface)"}
          fillOpacity={senate ? 0.85 : 1}
          stroke="var(--color-ink)"
          strokeWidth={shape.stroke * 1.4}
          strokeLinejoin="round"
        />
        {shape.districts.map((d, i) => (
          <path key={i} d={d} fill="none" stroke="var(--color-ink-faint)" strokeWidth={shape.stroke * 0.6} strokeOpacity={0.6} strokeLinejoin="round" />
        ))}
        {shape.seat && (
          <path d={shape.seat} fill={color} fillOpacity={0.9} stroke="var(--color-ink)" strokeWidth={shape.stroke * 1.6} strokeLinejoin="round" />
        )}
        {shape.ring && <circle cx={shape.ring.x} cy={shape.ring.y} r={shape.ring.r} fill="none" stroke={color} strokeWidth={shape.stroke * 1.6} />}
      </svg>
    </Link>
  );
}
