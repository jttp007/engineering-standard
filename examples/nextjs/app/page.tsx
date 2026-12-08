import Link from "next/link";

export default function Home() {
  return (
    <>
      <h1>Projects example</h1>
      <p>
        A small Next.js application that shows the standard: authorization in a data access layer,
        validated Server Functions, a CSP with nonces, and forms that work without JavaScript.
      </p>
      <p>
        <Link href="/projects">Go to your projects</Link>
      </p>
    </>
  );
}
