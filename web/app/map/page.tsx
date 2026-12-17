import type { Metadata } from "next";
import { DistrictMap } from "@/components/district-map";

export const metadata: Metadata = { title: "Map" };

export default function MapPage() {
  return (
    <main className="fixed inset-0 md:static">
      <DistrictMap />
    </main>
  );
}
