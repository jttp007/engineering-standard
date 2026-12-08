// Only same-site relative paths are allowed as a post-sign-in destination.
export const DEFAULT_DESTINATION = "/projects";

export function safeDestination(value: unknown): string {
  if (typeof value !== "string" || value.length === 0 || value.length > 200) return DEFAULT_DESTINATION;
  // A path, not a URL or a relative reference ("projects"), and no control characters.
  if (!value.startsWith("/")) return DEFAULT_DESTINATION;
  if (/[\u0000-\u001f\u007f]/.test(value)) return DEFAULT_DESTINATION;
  // Parse it the way a browser would: "//evil.example" and "/\\evil.example" both name another host,
  // so comparing origins catches them, along with any trick a hand-written check would miss.
  const url = new URL(value, "http://placeholder.invalid");
  if (url.origin !== "http://placeholder.invalid") return DEFAULT_DESTINATION;
  return url.pathname + url.search;
}
