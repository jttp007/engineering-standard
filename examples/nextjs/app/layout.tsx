import type { Metadata } from "next";
import type { ReactNode } from "react";
import Link from "next/link";
import { currentUser } from "../lib/server/auth";
import { signOutAction } from "./signin/actions";
import "./globals.css";

export const metadata: Metadata = { title: { default: "Projects", template: "%s | Projects" } };

// The layout reads the session, so every page renders per request. That is also what a
// nonce-based CSP needs: a static page cannot carry a fresh nonce.
export default async function RootLayout({ children }: { children: ReactNode }) {
  const user = await currentUser();
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main">Skip to main content</a>
        <header>
          <nav aria-label="Main">
            <Link href="/">Home</Link>
            <Link href="/projects">Projects</Link>
            {user === null ? (
              <Link href="/signin">Sign in</Link>
            ) : (
              <form action={signOutAction}>
                <span>Signed in as {user.displayName} </span>
                <button className="link-button" type="submit">Sign out</button>
              </form>
            )}
          </nav>
        </header>
        <main id="main" tabIndex={-1}>{children}</main>
      </body>
    </html>
  );
}
