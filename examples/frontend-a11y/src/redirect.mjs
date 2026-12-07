// Validate a post-login or post-action redirect target supplied by a client.
// Only same-origin relative paths are allowed; anything else falls back to a fixed default.
const BASE = "https://app.invalid";

export function safeRedirect(target, fallback = "/") {
  if (typeof target !== "string" || target.length === 0 || target.length > 2048) return fallback;
  // Must be a path: starts with exactly one slash. Reject "//host", "/\host", and control characters.
  if (!target.startsWith("/") || target.startsWith("//") || /[\\\u0000-\u001f\u007f]/.test(target)) {
    return fallback;
  }
  let parsed;
  try {
    parsed = new URL(target, BASE);
  } catch {
    return fallback;
  }
  if (parsed.origin !== BASE) return fallback;
  return parsed.pathname + parsed.search + parsed.hash;
}
