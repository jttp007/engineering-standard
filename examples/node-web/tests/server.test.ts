import assert from "node:assert/strict";
import { once } from "node:events";
import { Agent, request, type Server } from "node:http";
import { describe, test } from "node:test";

import {
  closeGracefully,
  createHttpServer,
  listen,
  PRODUCTION_LIMITS,
  type ServerLimits,
} from "../src/shared/server.ts";
import { delay, rawSocket } from "./helpers.ts";

const LIMITS: ServerLimits = {
  headersTimeoutMs: 300,
  requestTimeoutMs: 600,
  keepAliveTimeoutMs: 300,
  checkIntervalMs: 25,
  maxHeaderBytes: 4 * 1024,
  maxRequestsPerSocket: 100,
};

async function serve(
  handler: Parameters<typeof createHttpServer>[0],
  limits: ServerLimits = LIMITS,
): Promise<{ server: Server; port: number; calls: () => number }> {
  let calls = 0;
  const server = createHttpServer((req, res) => {
    calls += 1;
    handler(req, res);
  }, limits);
  const { port } = await listen(server, 0, "127.0.0.1");
  return { server, port, calls: () => calls };
}

describe("server limits", () => {
  test("every limit is set explicitly", () => {
    const server = createHttpServer(() => undefined, PRODUCTION_LIMITS);
    assert.equal(server.headersTimeout, 10_000);
    assert.equal(server.requestTimeout, 30_000);
    assert.equal(server.keepAliveTimeout, 65_000);
    assert.equal(server.maxRequestsPerSocket, 1_000);
    assert.ok(server.headersTimeout <= server.requestTimeout);
  });

  test("slow headers (slowloris) get 408 and the connection is closed", async () => {
    const { server, port, calls } = await serve((_req, res) => res.end("ok"));
    try {
      const client = await rawSocket(port);
      client.socket.write("GET / HTTP/1.1\r\nHost: localhost\r\n");
      const drip = setInterval(() => client.socket.write("X-Drip: 1\r\n"), 50);
      const elapsed = await client.closed;
      clearInterval(drip);
      assert.match(client.received(), /^HTTP\/1\.1 408 /);
      assert.ok(elapsed >= 250 && elapsed < 1_500, `closed after ${elapsed} ms`);
      assert.equal(calls(), 0);
    } finally {
      await closeGracefully(server, 500);
    }
  });

  test("a connection that never sends anything is closed by the header timeout", async () => {
    const { server, port } = await serve((_req, res) => res.end("ok"));
    try {
      const client = await rawSocket(port);
      const elapsed = await client.closed;
      assert.ok(elapsed < 1_500, `closed after ${elapsed} ms`);
    } finally {
      await closeGracefully(server, 500);
    }
  });

  test("a slow body is cut off by the request timeout", async () => {
    const { server, port } = await serve((req, res) => {
      req.resume();
      req.on("end", () => res.end("ok"));
    });
    try {
      const client = await rawSocket(port);
      client.socket.write(
        "POST / HTTP/1.1\r\nHost: localhost\r\nContent-Length: 1000\r\n\r\n",
      );
      const drip = setInterval(() => client.socket.write("x"), 50);
      const elapsed = await client.closed;
      clearInterval(drip);
      assert.ok(elapsed >= 550 && elapsed < 2_000, `closed after ${elapsed} ms`);
      assert.doesNotMatch(client.received(), /200 OK/);
    } finally {
      await closeGracefully(server, 500);
    }
  });

  test("oversized headers get 431", async () => {
    const { server, port, calls } = await serve((_req, res) => res.end("ok"));
    try {
      const client = await rawSocket(port);
      client.socket.write(`GET / HTTP/1.1\r\nHost: localhost\r\nX-Big: ${"a".repeat(8_000)}\r\n\r\n`);
      await client.closed;
      assert.match(client.received(), /^HTTP\/1\.1 431 /);
      assert.equal(calls(), 0);
    } finally {
      await closeGracefully(server, 500);
    }
  });

  test("an idle keep-alive connection is closed after the keep-alive timeout", async () => {
    const { server, port } = await serve((_req, res) => res.end("ok"));
    try {
      const client = await rawSocket(port);
      client.socket.write("GET / HTTP/1.1\r\nHost: localhost\r\n\r\n");
      const elapsed = await client.closed;
      assert.match(client.received(), /^HTTP\/1\.1 200 /);
      assert.match(client.received(), /Connection: keep-alive/i);
      // Node adds server.keepAliveTimeoutBuffer (1 s by default on 22.23) to
      // the advertised timeout before it closes the socket.
      assert.ok(elapsed >= 250 && elapsed < 3_000, `closed after ${elapsed} ms`);
    } finally {
      await closeGracefully(server, 500);
    }
  });
});

describe("graceful shutdown", () => {
  const slowLimits: ServerLimits = { ...LIMITS, keepAliveTimeoutMs: 30_000, headersTimeoutMs: 5_000, requestTimeoutMs: 10_000 };

  function get(port: number, agent: Agent): Promise<{ status: number; connection: string | undefined; body: string }> {
    return new Promise((resolve, reject) => {
      request({ host: "127.0.0.1", port, path: "/", agent }, (res) => {
        let body = "";
        res.setEncoding("utf8");
        res.on("data", (chunk: string) => (body += chunk));
        res.on("end", () =>
          resolve({ status: res.statusCode ?? 0, connection: res.headers.connection, body }),
        );
      })
        .on("error", reject)
        .end();
    });
  }

  test("in-flight requests finish with Connection: close and shutdown does not wait for keep-alive", async () => {
    const { server, port } = await serve((_req, res) => {
      setTimeout(() => res.end("done"), 200);
    }, slowLimits);
    const agent = new Agent({ keepAlive: true });
    try {
      // One finished request leaves an idle keep-alive connection behind.
      assert.equal((await get(port, agent)).status, 200);
      const inFlight = get(port, agent);
      await delay(50);
      const started = performance.now();
      const outcome = closeGracefully(server, 5_000);
      const response = await inFlight;
      assert.deepEqual(response, { status: 200, connection: "close", body: "done" });
      assert.equal(await outcome, "drained");
      assert.ok(performance.now() - started < 1_000, "waited for a keep-alive timeout");
      await assert.rejects(get(port, new Agent()), { code: "ECONNREFUSED" });
    } finally {
      agent.destroy();
    }
  });

  test("a response already streaming when shutdown starts does not hold it either", async () => {
    const { server, port } = await serve((_req, res) => {
      res.writeHead(200, { "content-type": "text/plain" });
      res.write("first ");
      setTimeout(() => res.end("last"), 200);
    }, slowLimits);
    const agent = new Agent({ keepAlive: true });
    try {
      const pending = get(port, agent);
      await delay(50); // The headers (with keep-alive) are already sent.
      const started = performance.now();
      assert.equal(await closeGracefully(server, 5_000), "drained");
      assert.ok(performance.now() - started < 1_000, "waited for the keep-alive timeout");
      assert.equal((await pending).body, "first last");
    } finally {
      agent.destroy();
    }
  });

  test("a connection that was opened but never used does not hold shutdown", async () => {
    const { server, port } = await serve((_req, res) => res.end("ok"), slowLimits);
    const spare = await rawSocket(port);
    const started = performance.now();
    assert.equal(await closeGracefully(server, 5_000), "drained");
    assert.ok(performance.now() - started < 500);
    await spare.closed;
  });

  test("anti-pattern: before Node.js 26, server.close() alone waits on a never-used connection", async () => {
    // A 300 ms header timeout would close this connection if the server were
    // open (see "a connection that never sends anything" above).
    const { server, port } = await serve((_req, res) => res.end("ok"), LIMITS);
    const spare = await rawSocket(port);
    let closed = false;
    server.close(() => {
      closed = true;
    });
    await delay(700); // Well past LIMITS.headersTimeoutMs (300 ms).
    // Observed: Node.js 22.23.5 and 24.22.3 stop the header-timeout checks on
    // close(), so nothing ends the connection; Node.js 26.13.1 closes it.
    const major = Number(process.versions.node.split(".")[0]);
    assert.equal(closed, major >= 26, `Node.js ${process.versions.node}`);
    server.closeAllConnections();
    await spare.closed;
    if (!closed) {
      await once(server, "close");
    }
  });

  test("requests still running after the grace period are cut off", async () => {
    const { server, port } = await serve(() => {
      // Never answers.
    }, slowLimits);
    const pending = get(port, new Agent()).catch((error: unknown) => error);
    await delay(50);
    const started = performance.now();
    assert.equal(await closeGracefully(server, 300), "forced");
    const elapsed = performance.now() - started;
    assert.ok(elapsed >= 280 && elapsed < 1_500, `took ${elapsed} ms`);
    const error = await pending;
    assert.ok(error instanceof Error);
    assert.equal((error as NodeJS.ErrnoException).code, "ECONNRESET");
  });
});
