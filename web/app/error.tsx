"use client";

export default function Failed({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="mx-auto max-w-xl px-6 py-24 text-center">
      <h1 className="font-display text-[24px] font-semibold tracking-tight">Couldn’t load this page</h1>
      <p className="mt-2 text-[15px] text-ink-muted">The database may be starting up or busy. Try again in a moment.</p>
      <button onClick={reset} className="press mt-6 rounded-full bg-ink px-5 py-2.5 text-[15px] font-medium text-bg">
        Try again
      </button>
    </main>
  );
}
