import { isLayer, tile, validTile } from "@/lib/tiles";

export async function GET(_: Request, { params }: { params: Promise<{ layer: string; z: string; x: string; y: string }> }) {
  const { layer, z, x, y } = await params;
  const [zoom, col, row] = [Number(z), Number(x), Number(y)];
  if (!isLayer(layer) || !validTile(zoom, col, row)) return new Response("Not found", { status: 404 });
  const data = await tile(layer, zoom, col, row);
  return new Response(new Uint8Array(data), {
    headers: {
      "Content-Type": "application/vnd.mapbox-vector-tile",
      "Cache-Control": "public, max-age=3600",
    },
  });
}
