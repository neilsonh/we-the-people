export default function Loading() {
  return (
    <main className="mx-auto max-w-4xl px-4 pb-32 pt-4 md:px-8 md:pt-8" aria-busy>
      <div className="skeleton h-5 w-20 rounded" />
      <div className="mt-6 flex flex-col gap-5 md:flex-row md:items-center md:gap-7">
        <div className="skeleton h-28 w-28 rounded-full" />
        <div className="space-y-3">
          <div className="skeleton h-9 w-64 rounded-lg" />
          <div className="skeleton h-4 w-72 rounded" />
        </div>
      </div>
      <div className="mt-10 grid grid-cols-2 gap-3 md:grid-cols-4">
        {Array.from({ length: 8 }, (_, i) => (
          <div key={i} className="skeleton h-[132px] rounded-[var(--radius-card)]" />
        ))}
      </div>
    </main>
  );
}
