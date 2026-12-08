// Read and check the environment once, at server start (see instrumentation.ts).
export type Config = { appOrigin: string };

export function loadConfig(env: Record<string, string | undefined> = process.env): Config {
  const raw = env.APP_ORIGIN;
  if (raw === undefined || raw === "") throw new Error("APP_ORIGIN is required, for example https://projects.example.com");
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new Error("APP_ORIGIN must be an absolute URL");
  }
  if (url.origin !== raw) throw new Error("APP_ORIGIN must be an origin only: scheme, host and port, with no path");
  const local = url.hostname === "localhost" || url.hostname === "127.0.0.1";
  if (url.protocol !== "https:" && !local) throw new Error("APP_ORIGIN must use https outside localhost");
  return { appOrigin: url.origin };
}
