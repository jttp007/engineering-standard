import { NextResponse, type NextRequest } from "next/server";

// Runs before every matched request. It does two things:
// 1. Sets a Content-Security-Policy with a fresh nonce, on the response for the browser and on
//    the request for Next.js, which adds the nonce to every script it renders.
// 2. Sends visitors without a session cookie away from /projects early. This is an optimisation
//    only: the data access layer checks the session again on every read and write.
export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const csp = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'`,
    `style-src 'self' 'nonce-${nonce}'`,
    "img-src 'self' blob: data:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");

  const { pathname, search } = request.nextUrl;
  if (pathname.startsWith("/projects") && !request.cookies.has("__Host-session")) {
    const signIn = new URL("/signin", request.url);
    signIn.searchParams.set("next", pathname + search);
    const response = NextResponse.redirect(signIn, 303);
    response.headers.set("Content-Security-Policy", csp);
    return response;
  }

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  // Skip build assets; they are immutable files with no personal data.
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
