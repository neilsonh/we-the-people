export function More({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <details className="group border-t border-line">
      <summary className="cursor-pointer list-none px-5 py-3.5 text-[14px] font-semibold transition-colors duration-150 hover:bg-raised">
        <span className="group-open:hidden">{label}</span>
        <span className="hidden group-open:inline">Show fewer</span>
      </summary>
      <ul className="divide-y divide-line border-t border-line">{children}</ul>
    </details>
  );
}
