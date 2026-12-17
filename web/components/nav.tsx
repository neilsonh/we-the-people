"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const TABS = [
  { href: "/", label: "People", active: (path: string) => path === "/" || path.startsWith("/people") || path.startsWith("/bills") },
  { href: "/map", label: "Map", active: (path: string) => path.startsWith("/map") },
  { href: "/lobbying", label: "Lobbying", active: (path: string) => path.startsWith("/lobbying") },
];

function Tabs({ path }: { path: string }) {
  return (
    <div className="flex rounded-full bg-fill p-1">
      {TABS.map((tab) => {
        const on = tab.active(path);
        return (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={on ? "page" : undefined}
            className={`press rounded-full px-5 py-1.5 text-[15px] font-medium ${
              on ? "bg-surface text-ink shadow-[0_1px_3px_rgb(0_0_0/0.12)]" : "text-ink-muted hover:text-ink"
            }`}
          >
            {tab.label}
          </Link>
        );
      })}
    </div>
  );
}

export function Nav() {
  const path = usePathname();
  return (
    <>
      <header className="glass sticky top-0 z-30 hidden border-b border-line md:block">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-8">
          <Link href="/" className="font-display text-[17px] font-semibold tracking-tight">
            We the People
          </Link>
          <Tabs path={path} />
        </div>
      </header>
      <nav
        aria-label="Sections"
        className="fixed inset-x-0 bottom-0 z-30 flex justify-center pb-[max(env(safe-area-inset-bottom),12px)] md:hidden"
      >
        <div className="glass rounded-full border border-line p-1 shadow-[0_8px_30px_rgb(0_0_0/0.12)]">
          <Tabs path={path} />
        </div>
      </nav>
    </>
  );
}
