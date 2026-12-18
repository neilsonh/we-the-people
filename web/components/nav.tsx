"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";
import { LevelSwitch, useLevel } from "@/components/level";
import type { Level } from "@/lib/people";

type Tab = { href: string; label: string; short?: string; active: (path: string) => boolean };

const under = (root: string) => (path: string) => path.startsWith(root);
const PEOPLE: Tab = { href: "/people", label: "People", active: under("/people") };
const COMMITTEES: Tab = { href: "/committees", label: "Committees", active: under("/committees") };
const LEADERBOARDS: Tab = { href: "/leaderboards", label: "Leaderboards", active: under("/leaderboards") };
const MAP: Tab = { href: "/map", label: "Map", active: under("/map") };

const TABS: Record<Level, Tab[]> = {
  federal: [
    { href: "/", label: "Now", active: (path) => path === "/" || path.startsWith("/bills") || path.startsWith("/lobbying") },
    PEOPLE,
    COMMITTEES,
    LEADERBOARDS,
    MAP,
  ],
  state: [
    { href: "/", label: "Now", active: (path) => path === "/" },
    { href: "/bills", label: "Bills", active: under("/bills") },
    PEOPLE,
    COMMITTEES,
    { ...LEADERBOARDS, short: "Leaders" },
    MAP,
  ],
};

function Tabs({ path, level }: { path: string; level: Level }) {
  return (
    <div className="flex rounded-full bg-fill p-1">
      {TABS[level].map((tab) => {
        const on = tab.active(path);
        return (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={on ? "page" : undefined}
            className={`press whitespace-nowrap rounded-full py-1.5 text-[13px] font-medium md:px-5 md:text-[15px] ${TABS[level].length > 5 ? "px-[7px] min-[380px]:px-2.5" : "px-2 min-[380px]:px-2.5"} ${
              on ? "bg-surface text-ink shadow-[0_1px_3px_rgb(0_0_0/0.12)]" : "text-ink-muted hover:text-ink"
            }`}
          >
            {tab.short ? (
              <>
                <span className="md:hidden">{tab.short}</span>
                <span className="hidden md:inline">{tab.label}</span>
              </>
            ) : (
              tab.label
            )}
          </Link>
        );
      })}
    </div>
  );
}

function Switch({ level }: { level: Level }) {
  return (
    <Suspense fallback={<div className="h-[30px] w-[150px] rounded-full bg-fill" />}>
      <LevelSwitch level={level} />
    </Suspense>
  );
}

export function Nav({ level: served }: { level: Level }) {
  const path = usePathname();
  const level = useLevel(served);
  return (
    <>
      <header className="glass sticky top-0 z-30 hidden border-b border-line md:block">
        <div className="mx-auto flex h-14 max-w-6xl items-center gap-5 px-8">
          <Link href="/" className="font-display text-[17px] font-semibold tracking-tight">
            We the People
          </Link>
          <Switch level={level} />
          <div className="ml-auto">
            <Tabs path={path} level={level} />
          </div>
        </div>
      </header>
      <header className="glass sticky top-0 z-30 border-b border-line pt-[env(safe-area-inset-top)] md:hidden">
        <div className="flex h-12 items-center justify-between px-4">
          <Link href="/" className="font-display text-[16px] font-semibold tracking-tight">
            We the People
          </Link>
          <Switch level={level} />
        </div>
      </header>
      <nav
        aria-label="Sections"
        className="fixed inset-x-0 bottom-0 z-30 flex justify-center pb-[max(env(safe-area-inset-bottom),12px)] md:hidden"
      >
        <div className="glass-solid max-w-[calc(100vw-16px)] rounded-full border border-line p-1 shadow-[0_8px_30px_rgb(0_0_0/0.12)]">
          <Tabs path={path} level={level} />
        </div>
      </nav>
    </>
  );
}
