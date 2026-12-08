import { getRequestEvent } from "$app/server";
import type { Cookies } from "@sveltejs/kit";
import { verifyPassword } from "../passwords.ts";
import { state } from "./state.ts";

export const SESSION_COOKIE = "__Host-session";
// __Host- means: Secure, Path=/, no Domain. Set secure explicitly: SvelteKit turns it off on
// http://localhost by default, and a browser drops a __Host- cookie that is not Secure.
const COOKIE_OPTIONS = { httpOnly: true, secure: true, sameSite: "lax", path: "/" } as const;

export type User = { id: string; displayName: string };

// Demonstration accounts; the shared password is in the README. A real system keeps these in a database.
const ACCOUNTS: Record<string, { displayName: string; salt: string; hash: string }> = {
  alice: { displayName: "Alice", salt: "9c1f4e2a7b6d3c58", hash: "be366363685655de47c485c0500365c00a84a93d3e25c087ee90cad3908b9f5a" },
  bob: { displayName: "Bob", salt: "4d8e2b7a1f6c9e03", hash: "ed8545d1980bae5ae6aac9b1e0fe000cefcea2dd1939a1c60f9d84f6b41e4b40" },
  carol: { displayName: "Carol", salt: "6a3c9e1d4b7f2a85", hash: "5886d50e5339583cf28cf26064365ca7ec23ed88e1950d4da673a3da781a9a59" },
  dave: { displayName: "Dave", salt: "2e7b5f9a0c4d8e16", hash: "1528e3e1b53d0fd23129d38cfb18724b10a943024c2be49c4cf8fea7bf57cf1e" },
};

export class UnauthenticatedError extends Error {
  constructor() {
    super("No valid session");
  }
}

export function userFromCookies(cookies: Cookies): User | null {
  const session = state().sessions.find(cookies.get(SESSION_COOKIE));
  if (session === null) return null;
  const account = ACCOUNTS[session.userId];
  return account === undefined ? null : { id: session.userId, displayName: account.displayName };
}

// For the data layer: reads the current request's cookie itself instead of trusting a caller
// (or a layout load that ran in parallel) to have checked it.
export function requireUser(): User {
  const user = userFromCookies(getRequestEvent().cookies);
  if (user === null) throw new UnauthenticatedError();
  return user;
}

export type SignInOutcome = "ok" | "invalid" | "locked";

export function signIn(cookies: Cookies, username: string, password: string): SignInOutcome {
  const key = username.toLowerCase();
  const limiter = state().signInFailures;
  const account = ACCOUNTS[key];
  // Hash even for unknown users so the response time does not reveal which names exist.
  const valid = verifyPassword(password, account?.salt ?? "unknown-user-salt", account?.hash ?? "00".repeat(32));
  if (!valid || account === undefined) {
    return limiter.hit(key) ? "invalid" : "locked";
  }
  // A locked account stays locked until the window ends, even with the right password.
  if (!limiter.hit(key)) return "locked";
  limiter.reset(key);
  const { token, expiresAt } = state().sessions.create(key);
  cookies.set(SESSION_COOKIE, token, { ...COOKIE_OPTIONS, expires: new Date(expiresAt) });
  return "ok";
}

export function signOut(cookies: Cookies): void {
  state().sessions.revoke(cookies.get(SESSION_COOKIE));
  cookies.delete(SESSION_COOKIE, COOKIE_OPTIONS);
}
