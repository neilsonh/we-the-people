import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-xl px-6 py-24 text-center">
      <h1 className="font-display text-[24px] font-semibold tracking-tight">No one here</h1>
      <p className="mt-2 text-[15px] text-ink-muted">This person isn’t in office, or the link is wrong.</p>
      <Link href="/" className="press mt-6 inline-block rounded-full bg-ink px-5 py-2.5 text-[15px] font-medium text-bg">
        Back to People
      </Link>
    </main>
  );
}
