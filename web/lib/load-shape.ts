import { database } from "./db";

export type SeatShape = {
  viewBox: string;
  neighbors: string[];
  state: string;
  districts: string[];
  seat: string | null;
  stroke: number;
  ring: { x: number; y: number; r: number } | null;
};

function srid(state: string) {
  if (state === "AK") return 3338;
  if (["HI", "PR", "GU", "VI", "AS", "MP"].includes(state)) return 3857;
  return 5070;
}

export async function loadSeatShape(state: string, district: number | null): Promise<SeatShape | null> {
  const proj = srid(state);
  const { rows } = await database().query<{
    xmin: number;
    ymin: number;
    xmax: number;
    ymax: number;
    neighbors: string[] | null;
    state: string | null;
    districts: string[] | null;
    seat: string | null;
    cx: number | null;
    cy: number | null;
    size: number | null;
  }>(
    `with congress as (select congress_on(current_date) as n),
     home as (select ST_Transform(geom, $3::int) as g from state_shapes where congress = (select n from congress) and state = $1),
     box as (select ST_Expand(ST_Envelope(g), greatest(ST_XMax(g) - ST_XMin(g), ST_YMax(g) - ST_YMin(g)) * 0.12) as b,
                    greatest(ST_XMax(g) - ST_XMin(g), ST_YMax(g) - ST_YMin(g)) / 700 as tol from home)
     select ST_XMin(b) as xmin, ST_YMin(b) as ymin, ST_XMax(b) as xmax, ST_YMax(b) as ymax,
       (select array_agg(ST_AsSVG(ST_Simplify(ST_Intersection(ST_Transform(s.geom, $3::int), box.b), box.tol), 0, 0))
        from state_shapes s where s.congress = (select n from congress) and s.state <> $1
          and ST_Intersects(ST_Transform(s.geom, $3::int), box.b)) as neighbors,
       (select ST_AsSVG(ST_Simplify(g, box.tol), 0, 0) from home) as state,
       (select array_agg(ST_AsSVG(ST_Simplify(ST_Transform(d.geom, $3::int), box.tol), 0, 0))
        from district_shapes d where d.congress = (select n from congress) and d.state = $1
          and ($2::int is null or d.district <> $2)) as districts,
       (select ST_AsSVG(ST_Simplify(ST_Transform(d.geom, $3::int), box.tol / 2), 0, 0)
        from district_shapes d where d.congress = (select n from congress) and d.state = $1 and d.district = $2) as seat,
       sd.cx, sd.cy, sd.size
     from box left join lateral (
       select ST_X(ST_Centroid(e)) as cx, ST_Y(ST_Centroid(e)) as cy, greatest(ST_XMax(e) - ST_XMin(e), ST_YMax(e) - ST_YMin(e)) as size
       from (select ST_Envelope(ST_Transform(d.geom, $3::int)) as e from district_shapes d
             where d.congress = (select n from congress) and d.state = $1 and d.district = $2) seat_box
     ) sd on true`,
    [state, district, proj],
  );
  const r = rows[0];
  if (!r?.state) return null;
  const width = r.xmax - r.xmin;
  const height = r.ymax - r.ymin;
  return {
    viewBox: `${r.xmin} ${-r.ymax} ${width} ${height}`,
    neighbors: (r.neighbors ?? []).filter(Boolean),
    state: r.state,
    districts: district === null ? [] : (r.districts ?? []).filter(Boolean),
    seat: r.seat,
    stroke: Math.max(width, height) / 400,
    ring:
      r.cx !== null && r.cy !== null && r.size !== null && r.size < Math.max(width, height) / 8
        ? { x: r.cx, y: -r.cy, r: Math.max(r.size * 0.9, Math.max(width, height) / 22) }
        : null,
  };
}
