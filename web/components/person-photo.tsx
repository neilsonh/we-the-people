"use client";

import Image from "next/image";
import { useState } from "react";
import { initials, type Party } from "@/lib/people";

const RING: Record<Party, string> = {
  D: "ring-dem",
  R: "ring-rep",
  I: "ring-ind",
  O: "ring-oth",
};

export function PersonPhoto({
  name,
  photos,
  party,
  size = 44,
  ring = false,
}: {
  name: string;
  photos: string[];
  party: Party;
  size?: number;
  ring?: boolean;
}) {
  const [failures, setFailures] = useState(0);
  const src = photos[failures];
  return (
    <div
      className={`relative shrink-0 overflow-hidden rounded-full bg-fill ${
        ring ? `ring-2 ring-offset-2 ring-offset-bg ${RING[party]}` : ""
      }`}
      style={{ width: size, height: size }}
    >
      {src ? (
        <Image
          key={src}
          src={src}
          alt=""
          fill
          unoptimized
          sizes={`${size}px`}
          loading="lazy"
          className="object-cover object-[50%_20%]"
          onError={() => setFailures((n) => n + 1)}
        />
      ) : (
        <span
          className="flex h-full w-full items-center justify-center font-medium text-ink-muted"
          style={{ fontSize: Math.max(12, size * 0.36) }}
        >
          {initials(name)}
        </span>
      )}
    </div>
  );
}
