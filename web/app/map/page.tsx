import type { Metadata } from "next";
import { DistrictMap } from "@/components/district-map";
import { LevelSync } from "@/components/level";
import { currentLevel } from "@/lib/level";

export const metadata: Metadata = { title: "Map" };

export default async function MapPage() {
  const level = await currentLevel();
  return (
    <main className="fixed inset-x-0 bottom-0 top-[calc(env(safe-area-inset-top)+3rem)] md:static">
      <LevelSync level={level} />
      <DistrictMap key={level} level={level} />
    </main>
  );
}
