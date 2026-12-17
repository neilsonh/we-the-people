export default function Loading() {
  return (
    <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pt-10" aria-busy>
      <div className="skeleton h-9 w-40 rounded-lg" />
      <div className="skeleton mt-3 h-4 w-56 rounded" />
      <div className="skeleton mt-6 h-[116px] rounded-[var(--radius-card)]" />
      <div className="skeleton mt-6 h-9 rounded-[10px]" />
      <div className="mt-6 space-y-px overflow-hidden rounded-[var(--radius-card)]">
        {Array.from({ length: 8 }, (_, i) => (
          <div key={i} className="flex items-center gap-3.5 bg-surface px-4 py-2.5">
            <div className="skeleton h-11 w-11 rounded-full" />
            <div className="flex-1 space-y-2">
              <div className="skeleton h-3.5 w-40 rounded" />
              <div className="skeleton h-3 w-56 rounded" />
            </div>
          </div>
        ))}
      </div>
    </main>
  );
}
