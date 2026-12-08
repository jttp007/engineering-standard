"use client";

// Shown when a server or client component throws. In production Next.js replaces server error
// messages with a digest, and this component shows neither: only a way to retry.
export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <>
      <h1>Something went wrong</h1>
      <p>We could not load this page. Try again, and contact support if it keeps happening.</p>
      {error.digest !== undefined && <p>Reference: {error.digest}</p>}
      <button type="button" onClick={() => reset()}>Try again</button>
    </>
  );
}
