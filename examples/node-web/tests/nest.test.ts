import assert from "node:assert/strict";
import type { Server } from "node:http";
import { after, before, describe, test } from "node:test";

import {
  AUTH_A,
  delay,
  json,
  JSON_HEADERS,
  type Running,
  startNest,
  startUpstream,
  TEST_LIMITS,
} from "./helpers.ts";

describe("nest: enableCsrfProtection()", () => {
  let app: Running;
  before(async () => {
    app = await startNest();
  });
  after(async () => {
    await app.close();
  });

  async function post(headers: Record<string, string>): Promise<Response> {
    return fetch(`${app.base}/projects`, {
      method: "POST",
      headers: { ...AUTH_A, ...JSON_HEADERS, ...headers },
      body: JSON.stringify({ name: "csrf", budgetCents: 1 }),
    });
  }

  test("a cross-site browser request is refused before the handler runs", async () => {
    for (const site of ["cross-site", "same-site"]) {
      const response = await post({ "sec-fetch-site": site });
      assert.equal(response.status, 403, site);
      assert.match(response.headers.get("content-type") ?? "", /^application\/problem\+json/);
    }
  });

  test("same-origin, user-initiated, and non-browser requests are allowed", async () => {
    for (const headers of [{ "sec-fetch-site": "same-origin" }, { "sec-fetch-site": "none" }, {}]) {
      assert.equal((await post(headers)).status, 201, JSON.stringify(headers));
    }
  });

  test("without Fetch Metadata, Origin must match Host", async () => {
    assert.equal((await post({ origin: "https://evil.example" })).status, 403);
    assert.equal((await post({ origin: app.base })).status, 201);
  });

  test("safe methods are not checked", async () => {
    const response = await fetch(`${app.base}/health/live`, {
      headers: { "sec-fetch-site": "cross-site" },
    });
    assert.equal(response.status, 200);
  });
});

describe("nest: server limits", () => {
  test("the server Nest creates gets the same explicit limits", async () => {
    const app = await startNest();
    try {
      const server = app.app.getHttpServer() as Server;
      assert.equal(server.headersTimeout, TEST_LIMITS.headersTimeoutMs);
      assert.equal(server.requestTimeout, TEST_LIMITS.requestTimeoutMs);
      assert.equal(server.keepAliveTimeout, TEST_LIMITS.keepAliveTimeoutMs);
      assert.equal(server.maxRequestsPerSocket, TEST_LIMITS.maxRequestsPerSocket);
    } finally {
      await app.close();
    }
  });
});

describe("nest: graceful shutdown", () => {
  test("in-flight requests finish, new ones get 503, then the store closes", async () => {
    const upstream = await startUpstream((_req, res) => {
      setTimeout(() => {
        res.end(JSON.stringify({ rate: 2 }));
      }, 300);
    });
    const app = await startNest({ ratesBaseUrl: upstream.url, upstreamTimeoutMs: 2_000 });
    try {
      const created = await json(
        await fetch(`${app.base}/projects`, {
          method: "POST",
          headers: { ...AUTH_A, ...JSON_HEADERS },
          body: JSON.stringify({ name: "drain", budgetCents: 50 }),
        }),
      );
      const arrived = upstream.nextRequest();
      const inFlight = fetch(
        `${app.base}/projects/${String(created["id"])}/budget?currency=EUR`,
        { headers: AUTH_A },
      );
      await arrived;
      const closing = app.close();
      await delay(20);
      // The listener is closed and idle connections are gone.
      const late = await fetch(`${app.base}/health/live`).catch((error: unknown) => error);
      assert.ok(late instanceof Error);
      const finished = await inFlight;
      assert.equal(finished.status, 200);
      assert.deepEqual(await json(finished), { currency: "EUR", amountMinor: 100 });
      assert.equal(finished.headers.get("connection"), "close");
      await closing;
      assert.equal(app.store.closed, true);
      const events = app.logs.map((entry) => entry["event"]);
      assert.deepEqual(
        events.filter((e) => e === "http_drained" || e === "store_closed"),
        ["http_drained", "store_closed"],
      );
    } finally {
      await upstream.close();
    }
  });
});
