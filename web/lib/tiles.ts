import { database } from "./db";
import { STATE_PARTY } from "./load-people";

export const LAYERS = ["house", "senate", "upper", "lower"] as const;
export type Layer = (typeof LAYERS)[number];

const BOUNDS = `bounds as (select ST_TileEnvelope($1, $2, $3) as env, ST_Transform(ST_TileEnvelope($1, $2, $3), 4326) as box)`;

function stateChamber(chamber: "upper" | "lower") {
  const shown =
    chamber === "upper"
      ? "d.chamber = 'upper'"
      : "(d.chamber = 'lower' or d.state not in (select state from state_district_shapes where chamber = 'lower'))";
  return `
    with ${BOUNDS},
    holders as (
      select d.state, d.chamber, d.code, case when count(distinct ${STATE_PARTY}) = 1 then min(${STATE_PARTY}) else 'S' end as party
      from state_district_people d
      join state_people s on s.id = d.person_id and s.in_office = 1
      group by d.state, d.chamber, d.code
    ),
    seats as (
      select d.state || '-' || d.code as key, d.state, d.chamber, d.code, d.name, coalesce(h.party, '') as party,
             ST_AsMVTGeom(ST_Transform(ST_Simplify(d.geom, $4), 3857), b.env, 4096, 64, true) as geom
      from state_district_shapes d
      cross join bounds b
      left join holders h on h.state = d.state and h.chamber = d.chamber and h.code = d.code
      where ${shown} and d.geom && b.box
    )
    select ST_AsMVT(seats, '${chamber}', 4096, 'geom') as tile from seats where geom is not null`;
}

const QUERIES: Record<Layer, string> = {
  house: `
    with ${BOUNDS},
    seats as (
      select d.state || '-' || d.district as key, d.state, d.district,
             coalesce(m.party, '') as party,
             ST_AsMVTGeom(ST_Transform(ST_Simplify(d.geom, $4), 3857), b.env, 4096, 64, true) as geom
      from district_shapes d
      cross join bounds b
      left join members m on m.in_office = 1 and m.chamber = 'house' and m.state = d.state
                         and coalesce(m.district, 0) = d.district
      where d.congress = congress_on(current_date) and d.geom && b.box
    )
    select ST_AsMVT(seats, 'house', 4096, 'geom') as tile from seats where geom is not null`,
  senate: `
    with ${BOUNDS},
    senators as (
      select state, string_agg(party, '' order by party) as parties
      from members where in_office = 1 and chamber = 'senate' group by state
    ),
    seats as (
      select s.state as key, s.state, coalesce(n.parties, '') as party,
             ST_AsMVTGeom(ST_Transform(ST_Simplify(s.geom, $4), 3857), b.env, 4096, 64, true) as geom
      from state_shapes s
      cross join bounds b
      left join senators n on n.state = s.state
      where s.congress = congress_on(current_date) and s.geom && b.box
    )
    select ST_AsMVT(seats, 'senate', 4096, 'geom') as tile from seats where geom is not null`,
  upper: stateChamber("upper"),
  lower: stateChamber("lower"),
};

const cache = new Map<string, Buffer>();
const CACHE_LIMIT = 3000;

export function isLayer(value: string): value is Layer {
  return (LAYERS as readonly string[]).includes(value);
}

export function tolerance(z: number) {
  return 360 / (4096 * 2 ** z) / 2;
}

export function validTile(z: number, x: number, y: number) {
  const size = 2 ** z;
  return Number.isInteger(z) && Number.isInteger(x) && Number.isInteger(y) && z >= 0 && z <= 14 && x >= 0 && y >= 0 && x < size && y < size;
}

export async function tile(layer: Layer, z: number, x: number, y: number) {
  const key = `${layer}/${z}/${x}/${y}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const { rows } = await database().query<{ tile: Buffer | null }>(QUERIES[layer], [z, x, y, tolerance(z)]);
  const data = rows[0]?.tile ?? Buffer.alloc(0);
  if (cache.size >= CACHE_LIMIT) cache.delete(cache.keys().next().value!);
  cache.set(key, data);
  return data;
}
