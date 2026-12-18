"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useSyncExternalStore, useTransition } from "react";
import { levelHome } from "@/lib/level-path";
import type { Level } from "@/lib/people";

const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function read(): Level {
  return document.cookie.split("; ").includes("level=state") ? "state" : "federal";
}

function write(level: Level) {
  document.cookie = `level=${level}; path=/; max-age=31536000; samesite=lax`;
  for (const listener of listeners) listener();
}

export function useLevel(server: Level) {
  return useSyncExternalStore(subscribe, read, () => server);
}

export function LevelSync({ level }: { level: Level }) {
  useEffect(() => {
    if (read() !== level) write(level);
  }, [level]);
  return null;
}

export function LevelSwitch({ level }: { level: Level }) {
  const router = useRouter();
  const path = usePathname();
  const params = useSearchParams();
  const [pending, startTransition] = useTransition();
  const choose = (next: Level) => {
    if (next === level) return;
    write(next);
    const target = levelHome(path, next);
    startTransition(() => {
      if (target === path && params.size === 0) router.refresh();
      else router.push(target);
    });
  };
  return (
    <div className={`flex rounded-full bg-fill p-[3px] transition-opacity duration-150 ${pending ? "opacity-60" : ""}`} role="tablist" aria-label="Congress or the states">
      {(["federal", "state"] as Level[]).map((l) => (
        <button
          key={l}
          role="tab"
          type="button"
          aria-selected={level === l}
          onClick={() => choose(l)}
          className={`press rounded-full px-3.5 py-1 text-[13px] font-semibold ${
            level === l ? "bg-ink text-bg" : "text-ink-muted hover:text-ink"
          }`}
        >
          {l === "federal" ? "Congress" : "States"}
        </button>
      ))}
    </div>
  );
}
