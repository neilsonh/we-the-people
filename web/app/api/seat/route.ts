import { loadSeat } from "@/lib/load-people";

export async function GET(request: Request) {
  const url = new URL(request.url);
  const layer = url.searchParams.get("layer");
  const state = (url.searchParams.get("state") ?? "").toUpperCase();
  const district = url.searchParams.get("district");
  if ((layer !== "house" && layer !== "senate") || !/^[A-Z]{2}$/.test(state)) {
    return Response.json({ error: "layer and state are required" }, { status: 400 });
  }
  if (layer === "house" && !/^\d+$/.test(district ?? "")) {
    return Response.json({ error: "district is required for the House" }, { status: 400 });
  }
  return Response.json(await loadSeat(layer, state, layer === "house" ? Number(district) : null));
}
