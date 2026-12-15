"use client";

import Image from "next/image";
import { useState } from "react";
import { initials, PARTY_NAMES, photoChoices, type Member } from "@/lib/members";

const RING: Record<Member["party"], string> = {
  D: "ring-dem",
  R: "ring-rep",
  I: "ring-ind",
};

export function MemberPhoto({ member, size = 88 }: { member: Member; size?: number }) {
  const [failures, setFailures] = useState(0);
  const src = photoChoices(member)[failures];
  return (
    <div
      className={`relative shrink-0 overflow-hidden rounded-full bg-line ring-[3px] ring-offset-[3px] ring-offset-bg ${RING[member.party]}`}
      style={{ width: size, height: size }}
      title={PARTY_NAMES[member.party]}
    >
      {src ? (
        <Image
          key={src}
          src={src}
          alt={member.name}
          fill
          sizes={`${size}px`}
          className="object-cover object-[50%_20%]"
          onError={() => setFailures((count) => count + 1)}
        />
      ) : (
        <span className="flex h-full w-full items-center justify-center text-lg font-medium text-ink-muted">
          {initials(member.name)}
        </span>
      )}
    </div>
  );
}
