import { once } from "node:events";
import {
  createServer,
  type IncomingMessage,
  type Server,
  type ServerResponse,
} from "node:http";
import { connect, type AddressInfo, type Socket } from "node:net";

import type { Express } from "express";
import type { NestExpressApplication } from "@nestjs/platform-express";

import { createExpressApp, type ExpressAppConfig } from "../src/express/app.ts";
import type { NestAppConfig } from "../src/nest/config.ts";
import { createNestApp } from "../src/nest/create-app.ts";
import { hashToken, type Identity } from "../src/shared/auth.ts";
import type { LogEntry } from "../src/shared/http.ts";
import { ProjectStore } from "../src/shared/projects.ts";
import {
  closeGracefully,
  createHttpServer,
  listen,
  type ServerLimits,
} from "../src/shared/server.ts";

export const TOKEN_A = "token-for-tenant-a-0123456789";
export const TOKEN_B = "token-for-tenant-b-0123456789";
export const AUTH_A = { authorization: `Bearer ${TOKEN_A}` };
export const AUTH_B = { authorization: `Bearer ${TOKEN_B}` };
export const JSON_HEADERS = { "content-type": "application/json" };

export function tokenTable(): Map<string, Identity> {
  return new Map([
    [hashToken(TOKEN_A), { tenantId: "tenant-a", userId: "alice" }],
    [hashToken(TOKEN_B), { tenantId: "tenant-b", userId: "bob" }],
  ]);
}

export const TEST_LIMITS: ServerLimits = {
  headersTimeoutMs: 2_000,
  requestTimeoutMs: 4_000,
  keepAliveTimeoutMs: 2_000,
  checkIntervalMs: 50,
  maxHeaderBytes: 16 * 1024,
  maxRequestsPerSocket: 100,
};

export interface Running {
  readonly kind: "express" | "nest";
  readonly base: string;
  readonly port: number;
  readonly logs: LogEntry[];
  readonly store: ProjectStore;
  /** The Express instance that routes requests (Nest's is inside its adapter). */
  readonly express: Express;
  close(): Promise<void>;
}

export interface Overrides {
  store?: ProjectStore;
  ratesBaseUrl?: URL;
  upstreamTimeoutMs?: number;
  trustedProxyHops?: number;
  rateLimit?: ExpressAppConfig["rateLimit"];
  isReady?: () => boolean;
}

const UNUSED_UPSTREAM = new URL("http://127.0.0.1:9/");

export async function startExpress(
  overrides: Overrides = {},
): Promise<Running & { app: Express; server: Server }> {
  const logs: LogEntry[] = [];
  const store = overrides.store ?? new ProjectStore();
  const app = createExpressApp({
    tokens: tokenTable(),
    store,
    ratesBaseUrl: overrides.ratesBaseUrl ?? UNUSED_UPSTREAM,
    upstreamTimeoutMs: overrides.upstreamTimeoutMs ?? 300,
    bodyLimitBytes: 1024,
    trustedProxyHops: overrides.trustedProxyHops ?? 0,
    rateLimit: overrides.rateLimit ?? { limit: 10_000, windowMs: 60_000 },
    log: (entry) => logs.push(entry),
    isReady: overrides.isReady ?? (() => true),
  });
  const server = createHttpServer(app, TEST_LIMITS);
  const { port } = await listen(server, 0, "127.0.0.1");
  return {
    kind: "express",
    app,
    express: app,
    server,
    base: `http://127.0.0.1:${port}`,
    port,
    logs,
    store,
    close: async () => {
      await closeGracefully(server, 1_000);
    },
  };
}

export async function startNest(
  overrides: Overrides = {},
): Promise<Running & { app: NestExpressApplication }> {
  const logs: LogEntry[] = [];
  const store = overrides.store ?? new ProjectStore();
  const config: NestAppConfig = {
    tokens: tokenTable(),
    store,
    ratesBaseUrl: overrides.ratesBaseUrl ?? UNUSED_UPSTREAM,
    upstreamTimeoutMs: overrides.upstreamTimeoutMs ?? 300,
    bodyLimitBytes: 1024,
    limits: TEST_LIMITS,
    shutdownGraceMs: 1_000,
    log: (entry) => logs.push(entry),
  };
  const app = await createNestApp(config);
  await app.listen(0, "127.0.0.1");
  const { port } = app.getHttpServer().address() as AddressInfo;
  return {
    kind: "nest",
    app,
    express: app.getHttpAdapter().getInstance() as Express,
    base: `http://127.0.0.1:${port}`,
    port,
    logs,
    store,
    close: async () => {
      await app.close();
    },
  };
}

export const KINDS = [
  ["express", startExpress],
  ["nest", startNest],
] as const;

export interface Upstream {
  readonly url: URL;
  /** Requests received so far, and whether the client went away early. */
  readonly seen: { path: string; aborted: boolean }[];
  /** Resolves when the next request arrives. */
  nextRequest(): Promise<void>;
  close(): Promise<void>;
}

/** A fake exchange-rate service on a real socket. */
export async function startUpstream(
  handler: (req: IncomingMessage, res: ServerResponse) => void,
): Promise<Upstream> {
  const seen: { path: string; aborted: boolean }[] = [];
  let waiting: (() => void)[] = [];
  const server = createServer((req, res) => {
    const entry = { path: req.url ?? "", aborted: false };
    seen.push(entry);
    res.once("close", () => {
      entry.aborted = !res.writableFinished;
    });
    const resolvers = waiting;
    waiting = [];
    for (const resolve of resolvers) {
      resolve();
    }
    handler(req, res);
  });
  const { port } = await listen(server, 0, "127.0.0.1");
  return {
    url: new URL(`http://127.0.0.1:${port}/v1/`),
    seen,
    nextRequest: () => new Promise((resolve) => waiting.push(resolve)),
    close: async () => {
      server.closeAllConnections();
      server.close();
      await once(server, "close");
    },
  };
}

export async function json(response: Response): Promise<Record<string, unknown>> {
  return (await response.json()) as Record<string, unknown>;
}

export function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** A raw TCP client for requests that fetch() refuses to send. */
export async function rawSocket(port: number): Promise<{
  socket: Socket;
  received: () => string;
  closed: Promise<number>;
}> {
  const socket = connect(port, "127.0.0.1");
  await once(socket, "connect");
  const started = performance.now();
  let data = "";
  socket.setEncoding("utf8");
  socket.on("data", (chunk: string) => {
    data += chunk;
  });
  socket.on("error", () => {
    // ECONNRESET is an expected way for the server to end a slow client.
  });
  const closed = new Promise<number>((resolve) => {
    socket.once("close", () => resolve(performance.now() - started));
  });
  return { socket, received: () => data, closed };
}
