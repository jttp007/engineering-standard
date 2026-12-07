import { createServer, type RequestListener, type Server, type ServerResponse } from "node:http";
import type { AddressInfo, Socket } from "node:net";

export interface ServerLimits {
  /** Time allowed to receive the complete request headers (slowloris). */
  readonly headersTimeoutMs: number;
  /** Time allowed to receive the complete request, body included. */
  readonly requestTimeoutMs: number;
  /** Idle time before a keep-alive connection is closed. */
  readonly keepAliveTimeoutMs: number;
  /** How often Node checks the two request timeouts. */
  readonly checkIntervalMs: number;
  readonly maxHeaderBytes: number;
  readonly maxRequestsPerSocket: number;
}

/**
 * Every limit is set explicitly, because defaults differ between Node.js
 * releases. The keep-alive timeout is longer than a typical load balancer idle
 * timeout (60 s) so the balancer, not Node, closes idle connections.
 */
export const PRODUCTION_LIMITS: ServerLimits = {
  headersTimeoutMs: 10_000,
  requestTimeoutMs: 30_000,
  keepAliveTimeoutMs: 65_000,
  checkIntervalMs: 1_000,
  maxHeaderBytes: 16 * 1024,
  maxRequestsPerSocket: 1_000,
};

interface Drain {
  readonly active: Set<ServerResponse>;
  /** Connections that have not started a request yet. */
  readonly unused: Set<Socket>;
  closing: boolean;
}

const drains = new WeakMap<Server, Drain>();

/**
 * Sets the limits that can be changed on an existing server, such as the one
 * a framework creates. `connectionsCheckingInterval` and `maxHeaderSize` can
 * only be passed when the server is created.
 */
export function applyLimits(server: Server, limits: ServerLimits): void {
  server.headersTimeout = limits.headersTimeoutMs;
  server.requestTimeout = limits.requestTimeoutMs;
  server.keepAliveTimeout = limits.keepAliveTimeoutMs;
  server.maxRequestsPerSocket = limits.maxRequestsPerSocket;
}

/** Records connections and in-flight responses so closeGracefully can drain them. */
export function trackConnections(server: Server): void {
  if (drains.has(server)) {
    return;
  }
  const drain: Drain = { active: new Set(), unused: new Set(), closing: false };
  server.on("connection", (socket: Socket) => {
    drain.unused.add(socket);
    socket.once("close", () => drain.unused.delete(socket));
  });
  server.prependListener("request", (request, response) => {
    drain.unused.delete(request.socket);
    drain.active.add(response);
    if (drain.closing) {
      response.shouldKeepAlive = false;
    }
    response.once("close", () => {
      drain.active.delete(response);
      if (drain.closing) {
        setImmediate(() => server.closeIdleConnections());
      }
    });
  });
  drains.set(server, drain);
}

export function createHttpServer(handler: RequestListener, limits: ServerLimits): Server {
  const server = createServer(
    {
      headersTimeout: limits.headersTimeoutMs,
      requestTimeout: limits.requestTimeoutMs,
      keepAliveTimeout: limits.keepAliveTimeoutMs,
      connectionsCheckingInterval: limits.checkIntervalMs,
      maxHeaderSize: limits.maxHeaderBytes,
    },
    handler,
  );
  server.maxRequestsPerSocket = limits.maxRequestsPerSocket;
  trackConnections(server);
  return server;
}

export async function listen(server: Server, port: number, host: string): Promise<AddressInfo> {
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, host, () => {
      server.off("error", reject);
      resolve();
    });
  });
  return server.address() as AddressInfo;
}

export type ShutdownOutcome = "drained" | "forced";

/**
 * Stops accepting connections, closes idle keep-alive connections and
 * connections that never sent a byte, lets in-flight requests finish
 * (answering them with `Connection: close`), and destroys whatever is left
 * after the grace period so the process can always exit.
 *
 * `server.close()` alone is not enough: it waits for keep-alive connections
 * to time out, and on Node.js 22 and 24 it stops the header-timeout checks, so
 * a connection that was opened but never used (HTTP clients open spare ones)
 * keeps it waiting
 * forever.
 */
export function closeGracefully(server: Server, graceMs: number): Promise<ShutdownOutcome> {
  const drain = drains.get(server);
  if (drain === undefined) {
    throw new Error("call trackConnections(server) before it accepts connections");
  }
  drain.closing = true;
  for (const response of drain.active) {
    if (!response.headersSent) {
      response.shouldKeepAlive = false;
    }
  }
  for (const socket of drain.unused) {
    if (socket.bytesRead === 0) {
      socket.destroy();
    }
  }
  return new Promise((resolve, reject) => {
    let outcome: ShutdownOutcome = "drained";
    const timer = setTimeout(() => {
      outcome = "forced";
      server.closeAllConnections();
    }, graceMs);
    server.close((error) => {
      clearTimeout(timer);
      if (error === undefined) {
        resolve(outcome);
      } else {
        reject(error);
      }
    });
    server.closeIdleConnections();
  });
}
