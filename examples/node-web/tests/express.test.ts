import assert from "node:assert/strict";
import { after, before, describe, test } from "node:test";

import express from "express";

import { closeGracefully, createHttpServer, listen } from "../src/shared/server.ts";
import { AUTH_A, json, type Running, startExpress, TEST_LIMITS } from "./helpers.ts";

async function hit(app: Running, forwardedFor?: string): Promise<number> {
  const response = await fetch(`${app.base}/nothing-here`, {
    headers: { ...AUTH_A, ...(forwardedFor === undefined ? {} : { "x-forwarded-for": forwardedFor }) },
  });
  await response.body?.cancel();
  return response.status;
}

describe("express: client address, trust proxy, and rate limits", () => {
  const limit = { limit: 3, windowMs: 60_000 };

  test("with no trusted proxy, X-Forwarded-For cannot dodge the limit", async () => {
    const app = await startExpress({ rateLimit: limit, trustedProxyHops: 0 });
    try {
      const statuses = [];
      for (let i = 0; i < 4; i += 1) {
        statuses.push(await hit(app, `198.51.100.${i}`));
      }
      assert.deepEqual(statuses, [404, 404, 404, 429]);
      const limited = await fetch(`${app.base}/nothing-here`, { headers: AUTH_A });
      assert.equal(limited.status, 429);
      assert.ok(Number(limited.headers.get("retry-after")) > 0);
      assert.equal((await json(limited))["title"], "Too Many Requests");
    } finally {
      await app.close();
    }
  });

  test("anti-pattern: trust proxy = true lets a client pick its own address", async () => {
    const app = await startExpress({ rateLimit: limit });
    app.app.set("trust proxy", true);
    try {
      const statuses = [];
      for (let i = 0; i < 6; i += 1) {
        statuses.push(await hit(app, `198.51.100.${i}`));
      }
      assert.ok(!statuses.includes(429), "a spoofed header bypassed nothing?");
    } finally {
      await app.close();
    }
  });

  test("one trusted hop uses the address that proxy appended", async () => {
    const app = await startExpress({ rateLimit: limit, trustedProxyHops: 1 });
    try {
      // The client controls everything left of the entry the proxy added.
      const statuses = [];
      for (let i = 0; i < 4; i += 1) {
        statuses.push(await hit(app, `10.0.0.${i}, 203.0.113.9`));
      }
      assert.deepEqual(statuses, [404, 404, 404, 429]);
      assert.equal(await hit(app, "203.0.113.10"), 404);
    } finally {
      await app.close();
    }
  });
});

describe("express: readiness", () => {
  test("readiness follows the process state; liveness does not", async () => {
    let ready = true;
    const app = await startExpress({ isReady: () => ready });
    try {
      assert.equal((await fetch(`${app.base}/health/ready`)).status, 200);
      ready = false;
      const notReady = await fetch(`${app.base}/health/ready`);
      assert.equal(notReady.status, 503);
      assert.equal((await fetch(`${app.base}/health/live`)).status, 200);
    } finally {
      await app.close();
    }
  });
});

describe("express: the default error handler", () => {
  let base = "";
  const servers: ReturnType<typeof createHttpServer>[] = [];

  async function bareApp(env: string): Promise<string> {
    const app = express();
    app.set("env", env);
    app.get("/boom", async () => {
      await Promise.resolve();
      throw new Error("password=hunter2 in connection string");
    });
    const server = createHttpServer(app, TEST_LIMITS);
    servers.push(server);
    const { port } = await listen(server, 0, "127.0.0.1");
    return `http://127.0.0.1:${port}`;
  }

  before(async () => {
    base = await bareApp("development");
  });
  after(async () => {
    await Promise.all(servers.map((server) => closeGracefully(server, 500)));
  });

  test("Express 5 sends a rejected async handler to the error handler", async () => {
    const response = await fetch(`${base}/boom`);
    assert.equal(response.status, 500);
  });

  test("anti-pattern: without a terminal handler, development mode leaks the stack", async () => {
    const leaked = await (await fetch(`${base}/boom`)).text();
    assert.match(leaked, /password=hunter2/);
    assert.match(leaked, /at .*app\.test\.js|at .*express\.test\.js/);
    const production = await bareApp("production");
    const hidden = await (await fetch(`${production}/boom`)).text();
    assert.doesNotMatch(hidden, /hunter2/);
  });
});
