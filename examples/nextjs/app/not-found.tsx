import Link from "next/link";

export default function NotFound() {
  return (
    <>
      <h1>Page not found</h1>
      <p>
        The page does not exist, or you do not have access to it. <Link href="/projects">Back to your projects</Link>
      </p>
    </>
  );
}
