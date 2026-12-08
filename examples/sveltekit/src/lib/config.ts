// adapter-node takes the public origin from ORIGIN; SvelteKit uses it for event.url and for its
// own CSRF check. Check it once at start-up (hooks.server.ts init) so a bad deployment stops.
export type Config = { origin: string };

export function loadConfig(env: Record<string, string | undefined>): Config {
  const raw = env.ORIGIN;
  if (raw === undefined || raw === "") throw new Error("ORIGIN is required, for example https://projects.example.com");
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new Error("ORIGIN must be an absolute URL");
  }
  if (url.origin !== raw) throw new Error("ORIGIN must be an origin only: scheme, host and port, with no path");
  const local = url.hostname === "localhost" || url.hostname === "127.0.0.1";
  if (url.protocol !== "https:" && !local) throw new Error("ORIGIN must use https outside localhost");
  return { origin: url.origin };
}
