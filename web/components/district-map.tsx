"use client";

import maplibregl, { type ExpressionSpecification, type MapGeoJSONFeature, type StyleSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { PARTY_TEXT } from "@/components/party-bar";
import { PersonPhoto } from "@/components/person-photo";
import type { SeatPerson } from "@/lib/load-people";
import { ordinal, percent, STATE_NAMES, type Level } from "@/lib/people";

type Layer = "house" | "senate" | "upper" | "lower";
type Selected = { layer: Layer; chamber: string; key: string; state: string; district: number | null; code: string | null; name: string | null };

const LAYERS: Record<Level, [Layer, Layer]> = { federal: ["house", "senate"], state: ["lower", "upper"] };
const LABELS: Record<Layer, string> = { house: "House", senate: "Senate", lower: "House", upper: "Senate" };
const SPLIT = "#8c6fc0";
const VACANT = "#dedee3";

const CONTIGUOUS: [[number, number], [number, number]] = [
  [-125, 24.3],
  [-66.9, 49.4],
];

type Box = [[number, number], [number, number]];

const PLACES: { label: string; box: Box; levels: Level[] }[] = [
  { label: "Lower 48", box: CONTIGUOUS, levels: ["federal", "state"] },
  { label: "Alaska", box: [[-170, 51], [-129.5, 71.6]], levels: ["federal", "state"] },
  { label: "Hawaii", box: [[-160.4, 18.8], [-154.7, 22.4]], levels: ["federal", "state"] },
  { label: "Puerto Rico", box: [[-67.4, 17.8], [-65.15, 18.6]], levels: ["federal", "state"] },
  { label: "Washington, D.C.", box: [[-77.13, 38.78], [-76.9, 39.0]], levels: ["federal", "state"] },
  { label: "U.S. Virgin Islands", box: [[-65.15, 17.6], [-64.5, 18.47]], levels: ["federal"] },
  { label: "Guam", box: [[144.55, 13.17], [145.02, 13.72]], levels: ["federal"] },
  { label: "Northern Mariana Islands", box: [[145.05, 14.05], [145.95, 15.35]], levels: ["federal"] },
  { label: "American Samoa", box: [[-170.95, -14.42], [-169.35, -14.12]], levels: ["federal"] },
];

function palette() {
  const css = getComputedStyle(document.documentElement);
  const read = (name: string) => css.getPropertyValue(name).trim();
  return {
    bg: read("--color-bg"),
    surface: read("--color-surface"),
    line: read("--color-bg"),
    ink: read("--color-ink"),
    dem: read("--color-dem"),
    rep: read("--color-rep"),
    ind: read("--color-ind"),
    oth: read("--color-oth"),
    split: SPLIT,
    empty: read("--color-fill") || "#d8d8dc",
  };
}

function fillColor(layer: Layer, c: ReturnType<typeof palette>): ExpressionSpecification {
  if (layer === "house") return ["match", ["get", "party"], "R", c.rep, "D", c.dem, "I", c.ind, VACANT];
  if (layer !== "senate") return ["match", ["get", "party"], "R", c.rep, "D", c.dem, "I", c.ind, "O", c.oth, "S", c.split, VACANT];
  return ["match", ["get", "party"], "RR", c.rep, "DD", c.dem, "DR", c.split, "#a9a9b0"];
}

function style(level: Level, layer: Layer, origin: string): StyleSpecification {
  const c = palette();
  const source = (name: Layer) => ({
    type: "vector" as const,
    tiles: [`${origin}/tiles/${name}/{z}/{x}/{y}`],
    minzoom: 0,
    maxzoom: 12,
    promoteId: "key",
  });
  return {
    version: 8,
    sources: Object.fromEntries([...new Set<Layer>([...LAYERS[level], "senate"])].map((name) => [name, source(name)])),
    layers: [
      { id: "background", type: "background", paint: { "background-color": c.bg } },
      ...LAYERS[level].flatMap((name) => [
        {
          id: `${name}-fill`,
          type: "fill" as const,
          source: name,
          "source-layer": name,
          layout: { visibility: name === layer ? ("visible" as const) : ("none" as const) },
          paint: {
            "fill-color": fillColor(name, c),
            "fill-opacity": ["case", ["boolean", ["feature-state", "selected"], false], 1, 0.78] as ExpressionSpecification,
          },
        },
        {
          id: `${name}-line`,
          type: "line" as const,
          source: name,
          "source-layer": name,
          layout: { visibility: name === layer ? ("visible" as const) : ("none" as const) },
          paint: {
            "line-color": ["case", ["boolean", ["feature-state", "selected"], false], c.ink, c.line] as ExpressionSpecification,
            "line-width": [
              "interpolate",
              ["linear"],
              ["zoom"],
              3,
              ["case", ["boolean", ["feature-state", "selected"], false], 2.5, 0.4],
              8,
              ["case", ["boolean", ["feature-state", "selected"], false], 3, 1.2],
            ] as ExpressionSpecification,
          },
        },
      ]),
      {
        id: "state-borders",
        type: "line",
        source: "senate",
        "source-layer": "senate",
        paint: {
          "line-color": c.ink,
          "line-opacity": 0.6,
          "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.9, 8, 2.2],
        },
      },
    ],
  };
}

function seatTitle(selected: Selected) {
  const state = STATE_NAMES[selected.state] ?? selected.state;
  if (selected.code !== null) return selected.name ?? state;
  if (selected.layer === "senate") return state;
  return selected.district === 0 ? `${state} at-large` : `${state} ${ordinal(selected.district ?? 0)} District`;
}

function Sheet({ selected, onClose }: { selected: Selected; onClose: () => void }) {
  const [people, setPeople] = useState<SeatPerson[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const query = new URLSearchParams({ layer: selected.chamber, state: selected.state });
    if (selected.district !== null) query.set("district", String(selected.district));
    if (selected.code !== null) query.set("code", selected.code);
    const controller = new AbortController();
    fetch(`/api/seat?${query}`, { signal: controller.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setPeople)
      .catch((e) => e.name !== "AbortError" && setFailed(true));
    return () => controller.abort();
  }, [selected]);

  return (
    <div className="sheet glass pointer-events-auto w-full max-w-md rounded-[var(--radius-card)] border border-line p-4 shadow-[0_12px_40px_rgb(0_0_0/0.18)]">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-[13px] font-medium text-ink-muted">
            {selected.code !== null ? (STATE_NAMES[selected.state] ?? selected.state) : selected.layer === "senate" ? "Senators" : "Representative"}
          </p>
          <h2 className="font-display text-[20px] font-semibold tracking-tight">{seatTitle(selected)}</h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="press flex h-8 w-8 items-center justify-center rounded-full bg-fill text-[17px] text-ink-muted"
        >
          ×
        </button>
      </div>
      <div className="mt-3 space-y-2">
        {failed && <p className="py-3 text-[15px] text-ink-muted">Couldn’t load who holds this seat.</p>}
        {!failed && people === null &&
          Array.from({ length: selected.layer === "senate" ? 2 : 1 }, (_, i) => (
            <div key={i} className="flex items-center gap-3 rounded-[14px] bg-surface p-3">
              <div className="skeleton h-12 w-12 rounded-full" />
              <div className="flex-1 space-y-2">
                <div className="skeleton h-3.5 w-36 rounded" />
                <div className="skeleton h-3 w-48 rounded" />
              </div>
            </div>
          ))}
        {people?.length === 0 && (
          <p className="py-3 text-[15px] text-ink-muted">{selected.code !== null ? "No one is listed for this district." : "This seat is vacant."}</p>
        )}
        {people?.map((p) => (
          <Link key={p.personId} href={`/people/${p.personId}`} className="press flex items-center gap-3 rounded-[14px] bg-surface p-3">
            <PersonPhoto name={p.name} photos={p.photos} party={p.party} size={48} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-[15px] font-semibold">{p.name}</p>
              <p className="tabular mt-0.5 text-[13px] text-ink-muted">
                <span className={`font-medium ${PARTY_TEXT[p.party]}`}>{p.partyName}</span>
                {p.missedPct !== null && ` · missed ${percent(p.missedPct)}`}
                {p.withPartyPct !== null && ` · with party ${percent(p.withPartyPct, 0)}`}
              </p>
            </div>
            <span aria-hidden className="text-[20px] text-ink-faint">›</span>
          </Link>
        ))}
      </div>
    </div>
  );
}

export function DistrictMap({ level }: { level: Level }) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const [layer, setLayer] = useState<Layer>(LAYERS[level][0]);
  const [selected, setSelected] = useState<Selected | null>(null);
  const layerRef = useRef(layer);
  const selectedRef = useRef<Selected | null>(null);

  const select = useCallback((next: Selected | null) => {
    const m = map.current;
    const previous = selectedRef.current;
    if (m && previous) m.setFeatureState({ source: previous.layer, sourceLayer: previous.layer, id: previous.key }, { selected: false });
    if (m && next) m.setFeatureState({ source: next.layer, sourceLayer: next.layer, id: next.key }, { selected: true });
    selectedRef.current = next;
    setSelected(next);
  }, []);

  useEffect(() => {
    if (!box.current) return;
    maplibregl.prewarm();
    const m = new maplibregl.Map({
      container: box.current,
      style: style(level, layerRef.current, window.location.origin),
      bounds: CONTIGUOUS,
      fitBoundsOptions: { padding: window.innerWidth < 768 ? { top: 150, bottom: 84, left: 12, right: 12 } : 24 },
      renderWorldCopies: false,
      minZoom: 1.5,
      maxZoom: 11,
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
      attributionControl: { compact: true, customAttribution: "U.S. Census Bureau" },
    });
    m.touchZoomRotate.disableRotation();
    map.current = m;

    const onClick = (event: maplibregl.MapMouseEvent & { features?: MapGeoJSONFeature[] }) => {
      const feature = event.features?.[0];
      if (!feature) return;
      const props = feature.properties as { key: string; state: string; district?: number; code?: string; name?: string; chamber?: string };
      select({
        layer: layerRef.current,
        chamber: props.chamber ?? layerRef.current,
        key: props.key,
        state: props.state,
        district: layerRef.current === "house" ? Number(props.district ?? 0) : null,
        code: level === "state" ? String(props.code ?? "") : null,
        name: props.name ?? null,
      });
    };
    for (const name of LAYERS[level]) {
      m.on("click", `${name}-fill`, onClick);
      m.on("mouseenter", `${name}-fill`, () => (m.getCanvas().style.cursor = "pointer"));
      m.on("mouseleave", `${name}-fill`, () => (m.getCanvas().style.cursor = ""));
    }

    const scheme = window.matchMedia("(prefers-color-scheme: dark)");
    const restyle = () => {
      m.setStyle(style(level, layerRef.current, window.location.origin));
      m.once("styledata", () => select(selectedRef.current));
    };
    scheme.addEventListener("change", restyle);
    return () => {
      scheme.removeEventListener("change", restyle);
      m.remove();
      map.current = null;
    };
  }, [select, level]);

  const switchLayer = (next: Layer) => {
    layerRef.current = next;
    setLayer(next);
    select(null);
    const m = map.current;
    if (!m) return;
    for (const name of LAYERS[level]) {
      for (const part of ["fill", "line"]) m.setLayoutProperty(`${name}-${part}`, "visibility", name === next ? "visible" : "none");
    }
  };

  const legend =
    level === "state"
      ? [
          ["bg-rep", "Republican"],
          ["bg-dem", "Democrat"],
          ["bg-ind", "Independent"],
          ["bg-oth", "Another party"],
          ["bg-[#8c6fc0]", "Shared by both parties"],
          ["bg-[#dedee3]", "No one listed"],
        ]
      : layer === "house"
      ? [
          ["bg-rep", "Republican"],
          ["bg-dem", "Democrat"],
          ["bg-ind", "Independent"],
          ["bg-[#dedee3]", "Vacant"],
        ]
      : [
          ["bg-rep", "Both Republican"],
          ["bg-dem", "Both Democrat"],
          ["bg-[#8c6fc0]", "Split"],
          ["bg-ind", "Includes an independent"],
        ];

  return (
    <div className="relative h-full w-full md:h-[calc(100dvh-3.5rem)]">
      <div ref={box} className="h-full w-full" />
      <div className="pointer-events-none absolute inset-x-0 top-0 flex flex-col gap-2 p-4 md:p-6">
        <div className="glass pointer-events-auto flex self-start rounded-full border border-line p-1 shadow-[0_4px_20px_rgb(0_0_0/0.1)]" role="tablist" aria-label="Map layer">
          {LAYERS[level].map((name) => (
            <button
              key={name}
              role="tab"
              type="button"
              aria-selected={layer === name}
              onClick={() => switchLayer(name)}
              className={`press rounded-full px-4 py-1.5 text-[14px] font-semibold ${
                layer === name ? "bg-surface text-ink shadow-[0_1px_3px_rgb(0_0_0/0.12)]" : "text-ink-muted"
              }`}
            >
              {LABELS[name]}
            </button>
          ))}
        </div>
        <div className="pointer-events-auto -mx-4 flex gap-1.5 overflow-x-auto px-4 [scrollbar-width:none] md:mx-0 md:flex-wrap md:px-0" aria-label="Jump to">
          {PLACES.filter((place) => place.levels.includes(level)).map((place) => (
            <button
              key={place.label}
              type="button"
              onClick={() => map.current?.fitBounds(place.box, { padding: 32, duration: 600 })}
              className="glass press shrink-0 rounded-full border border-line px-3 py-1 text-[12px] font-medium text-ink"
            >
              {place.label}
            </button>
          ))}
        </div>
        <div className="glass pointer-events-auto flex max-w-full gap-x-3 gap-y-1 self-start overflow-x-auto whitespace-nowrap rounded-[14px] border border-line px-3 py-2 text-[12px] text-ink-muted [scrollbar-width:none] md:flex-wrap">
          {legend.map(([color, label]) => (
            <span key={label} className="flex shrink-0 items-center gap-1.5">
              <span className={`h-2.5 w-2.5 rounded-full ${color}`} />
              {label}
            </span>
          ))}
        </div>
      </div>
      <div className="pointer-events-none absolute inset-x-0 bottom-0 flex justify-center px-3 pb-[calc(max(env(safe-area-inset-bottom),12px)+64px)] md:justify-start md:p-6">
        {selected && <Sheet key={selected.key + selected.layer} selected={selected} onClose={() => select(null)} />}
      </div>
    </div>
  );
}
