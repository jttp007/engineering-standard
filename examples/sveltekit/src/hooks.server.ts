import { randomUUID } from "node:crypto";
import type { Handle, HandleServerError, ServerInit } from "@sveltejs/kit/hooks";
import { loadConfig } from "#lib/config.ts";
import { userFromCookies } from "#lib/server/auth.ts";

// Runs once when the server starts. adapter-node awaits it before listening, so a throw stops the
// process with a non-zero exit (the start-up test checks this).
export const init: ServerInit = () => {
  loadConfig(process.env);
};

const SECURITY_HEADERS: Record<string, string> = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
  "Cross-Origin-Opener-Policy": "same-origin",
  "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
};

export const handle: Handle = async ({ event, resolve }) => {
  // For the layout's navigation only. Loads, actions and endpoints ask the data layer, which reads
  // the cookie again.
  event.locals.user = userFromCookies(event.cookies);
  const response = await resolve(event);
  for (const [name, value] of Object.entries(SECURITY_HEADERS)) response.headers.set(name, value);
  // SvelteKit sets no Cache-Control on pages. These read the session, so no shared cache may keep
  // them; a route that is public and cacheable sets its own header with setHeaders().
  if (!response.headers.has("cache-control")) response.headers.set("Cache-Control", "private, no-store");
  return response;
};

// Unexpected errors: log the detail with a reference, show the user only the reference.
export const handleError: HandleServerError = ({ kind, error, event }) => {
  if (kind !== "unknown") return;
  const reference = randomUUID();
  console.error(JSON.stringify({ level: "error", msg: "unhandled error", reference, route: event.route.id, error: String(error) }));
  return { message: "Something went wrong.", reference };
};
