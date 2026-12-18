import { loadSeat, loadStateSeat } from "@/lib/load-people";

export async function GET(request: Request) {
  const url = new URL(request.url);
  const layer = url.searchParams.get("layer");
  const state = (url.searchParams.get("state") ?? "").toUpperCase();
  const district = url.searchParams.get("district");
  const code = url.searchParams.get("code") ?? "";
  if (!/^[A-Z]{2}$/.test(state)) return Response.json({ error: "state is required" }, { status: 400 });
  if (layer === "upper" || layer === "lower") {
    if (!/^[A-Za-z0-9-]{1,8}$/.test(code)) return Response.json({ error: "code is required for a state district" }, { status: 400 });
    return Response.json(await loadStateSeat(layer, state, code));
  }
  if (layer !== "house" && layer !== "senate") return Response.json({ error: "layer is required" }, { status: 400 });
  if (layer === "house" && !/^\d+$/.test(district ?? "")) {
    return Response.json({ error: "district is required for the House" }, { status: 400 });
  }
  return Response.json(await loadSeat(layer, state, layer === "house" ? Number(district) : null));
}
