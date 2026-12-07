import * as z from "zod";

import type { Identity } from "./auth.ts";

export interface ServiceConfig {
  readonly port: number;
  readonly host: string;
  readonly ratesBaseUrl: URL;
  readonly tokens: ReadonlyMap<string, Identity>;
  readonly trustedProxyHops: number;
  readonly upstreamTimeoutMs: number;
  readonly bodyLimitBytes: number;
  readonly shutdownGraceMs: number;
}

/** Names the variables that are wrong; never their values, which may be secret. */
export class ConfigError extends Error {
  override readonly name = "ConfigError";
  readonly variables: readonly string[];

  constructor(variables: readonly string[]) {
    super(`invalid configuration: ${variables.join(", ")}`);
    this.variables = variables;
  }
}

const integer = (min: number, max: number) =>
  z
    .string()
    .regex(/^[0-9]{1,9}$/)
    .transform(Number)
    .pipe(z.int().min(min).max(max));

const LOOPBACK = new Set(["localhost", "127.0.0.1", "[::1]"]);

const ratesUrl = z
  .url()
  .transform((value) => new URL(value))
  .refine(
    (url) => url.protocol === "https:" || (url.protocol === "http:" && LOOPBACK.has(url.hostname)),
    "must use https (http is allowed only for loopback)",
  )
  .refine((url) => url.username === "" && url.password === "", "must not contain credentials")
  .transform((url) => (url.pathname.endsWith("/") ? url : new URL(`${url.pathname}/`, url)));

// tenant:user:sha256hex, comma-separated; the digest of each API token.
const tokenEntry = z
  .string()
  .regex(/^([a-z0-9-]{1,40}):([a-z0-9-]{1,40}):([0-9a-f]{64})$/)
  .transform((entry) => {
    const [tenantId = "", userId = "", digest = ""] = entry.split(":");
    return [digest, { tenantId, userId }] as const;
  });

const envSchema = z.object({
  PORT: integer(0, 65_535),
  HOST: z.string().min(1).default("127.0.0.1"),
  RATES_URL: ratesUrl,
  API_TOKENS: z
    .string()
    .transform((value) => value.split(",").filter((entry) => entry !== ""))
    .pipe(z.array(tokenEntry).min(1).max(1_000)),
  TRUST_PROXY_HOPS: integer(0, 5).default(0),
  UPSTREAM_TIMEOUT_MS: integer(50, 30_000).default(2_000),
  BODY_LIMIT_BYTES: integer(1, 1_048_576).default(16_384),
  SHUTDOWN_GRACE_MS: integer(100, 120_000).default(10_000),
});

export function loadConfig(env: Readonly<Record<string, string | undefined>>): ServiceConfig {
  const parsed = envSchema.safeParse(env);
  if (!parsed.success) {
    const names = new Set(parsed.error.issues.map((issue) => String(issue.path[0])));
    throw new ConfigError([...names].sort());
  }
  const value = parsed.data;
  return {
    port: value.PORT,
    host: value.HOST,
    ratesBaseUrl: value.RATES_URL,
    tokens: new Map(value.API_TOKENS),
    trustedProxyHops: value.TRUST_PROXY_HOPS,
    upstreamTimeoutMs: value.UPSTREAM_TIMEOUT_MS,
    bodyLimitBytes: value.BODY_LIMIT_BYTES,
    shutdownGraceMs: value.SHUTDOWN_GRACE_MS,
  };
}
