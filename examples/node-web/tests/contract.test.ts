// The same HTTP contract, checked against the Express app and the NestJS app.
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { after, before, describe, test } from "node:test";
import { gzipSync } from "node:zlib";

import { ProjectStore } from "../src/shared/projects.ts";
import {
  AUTH_A,
  AUTH_B,
  delay,
  json,
  JSON_HEADERS,
  KINDS,
  type Running,
  startUpstream,
  type Upstream,
} from "./helpers.ts";

const PUBLIC_ROUTES = new Set(["GET /health/live", "GET /health/ready"]);

interface Layer {
  route?: { path: string; methods: Record<string, boolean> };
  handle?: { stack?: Layer[] };
}

/** Every route registered on an Express instance, including nested routers. */
function routesOf(stack: readonly Layer[]): string[] {
  return stack.flatMap((layer) => {
    if (layer.route !== undefined) {
      const { path, methods } = layer.route;
      return Object.keys(methods).map((method) => `${method.toUpperCase()} ${path}`);
    }
    return layer.handle?.stack === undefined ? [] : routesOf(layer.handle.stack);
  });
}

class FailingStore extends ProjectStore {
  override findForTenant(): never {
    throw new Error("connect to db://admin:s3cret@db.internal failed");
  }
}

for (const [kind, start] of KINDS) {
  describe(`${kind}: HTTP contract`, () => {
    let app: Running;
    before(async () => {
      app = await start();
    });
    after(async () => {
      await app.close();
    });

    async function createProject(
      body: unknown,
      headers: Record<string, string> = AUTH_A,
    ): Promise<Response> {
      return fetch(`${app.base}/projects`, {
        method: "POST",
        headers: { ...headers, ...JSON_HEADERS },
        body: JSON.stringify(body),
      });
    }

    test("liveness is public", async () => {
      const response = await fetch(`${app.base}/health/live`);
      assert.equal(response.status, 200);
      assert.deepEqual(await json(response), { status: "ok" });
    });

    test("every route except the public ones requires a token", async () => {
      const routes = routesOf((app.express.router as unknown as { stack: Layer[] }).stack);
      // Guard against a walk that finds nothing and passes vacuously.
      for (const expected of ["POST /projects", "GET /projects/:id", "GET /projects/:id/budget"]) {
        assert.ok(routes.includes(expected), `${expected} not found in ${routes.join(", ")}`);
      }
      for (const route of routes) {
        if (PUBLIC_ROUTES.has(route)) {
          continue;
        }
        const [method = "", path = ""] = route.split(" ");
        const response = await fetch(`${app.base}${path.replaceAll(":id", randomUUID())}`, {
          method,
          headers: JSON_HEADERS,
          ...(method === "GET" ? {} : { body: "{}" }),
        });
        assert.equal(response.status, 401, route);
      }
    });

    test("401 is a problem with a Bearer challenge", async () => {
      for (const authorization of [
        undefined,
        "Bearer wrong-token-0123456789abcdef",
        "Basic YWxpY2U6c2VjcmV0",
        `Bearer  ${"x".repeat(30)}`,
      ]) {
        const response = await fetch(`${app.base}/projects/${randomUUID()}`, {
          headers: authorization === undefined ? {} : { authorization },
        });
        assert.equal(response.status, 401);
        assert.match(response.headers.get("content-type") ?? "", /^application\/problem\+json/);
        assert.equal(response.headers.get("www-authenticate"), 'Bearer realm="api"');
        const body = await json(response);
        assert.equal(body["title"], "Unauthorized");
        assert.equal(body["status"], 401);
      }
    });

    test("create returns 201, a Location, and only public fields", async () => {
      const response = await createProject({ name: "  Apollo  ", budgetCents: 12_500 });
      assert.equal(response.status, 201);
      const body = await json(response);
      assert.deepEqual(Object.keys(body).sort(), ["budgetCents", "id", "name"]);
      assert.equal(body["name"], "Apollo");
      assert.equal(response.headers.get("location"), `/projects/${String(body["id"])}`);
    });

    test("unknown fields are rejected, not ignored (mass assignment)", async () => {
      const response = await createProject({ name: "x", budgetCents: 1, tenantId: "tenant-b" });
      assert.equal(response.status, 422);
      const body = await json(response);
      assert.deepEqual(body["errors"], [{ pointer: "", detail: 'Unrecognized key: "tenantId"' }]);
    });

    test("values are not coerced", async () => {
      for (const budgetCents of ["12", 12.5, true, null]) {
        const response = await createProject({ name: "x", budgetCents });
        assert.equal(response.status, 422, JSON.stringify(budgetCents));
        const errors = (await json(response))["errors"] as { pointer: string }[];
        assert.deepEqual(
          errors.map((e) => e.pointer),
          ["/budgetCents"],
        );
      }
    });

    test("validation errors never echo the submitted value", async () => {
      const response = await createProject({
        name: { card: "4111 1111 1111 1111" },
        budgetCents: 1,
      });
      assert.equal(response.status, 422);
      const text = await response.text();
      assert.doesNotMatch(text, /4111/);
      assert.match(text, /"pointer":"\/name"/);
    });

    test("malformed JSON is a 400 that does not quote the body", async () => {
      const response = await fetch(`${app.base}/projects`, {
        method: "POST",
        headers: { ...AUTH_A, ...JSON_HEADERS },
        body: '{"password": "hunter2-secret"',
      });
      assert.equal(response.status, 400);
      assert.match(response.headers.get("content-type") ?? "", /^application\/problem\+json/);
      assert.doesNotMatch(await response.text(), /hunter2/);
    });

    test("a body over the limit is a 413 problem", async () => {
      const response = await createProject({ name: "x".repeat(2_000), budgetCents: 1 });
      assert.equal(response.status, 413);
      assert.equal((await json(response))["title"], "Content Too Large");
    });

    test("other media types and compressed bodies are a 415", async () => {
      const text = await fetch(`${app.base}/projects`, {
        method: "POST",
        headers: { ...AUTH_A, "content-type": "text/plain" },
        body: '{"name":"x","budgetCents":1}',
      });
      assert.equal(text.status, 415);
      const gzip = await fetch(`${app.base}/projects`, {
        method: "POST",
        headers: { ...AUTH_A, ...JSON_HEADERS, "content-encoding": "gzip" },
        body: gzipSync(JSON.stringify({ name: "x", budgetCents: 1 })),
      });
      assert.equal(gzip.status, 415);
    });

    test("another tenant's project looks exactly like a missing one", async () => {
      const created = await json(await createProject({ name: "Secret", budgetCents: 9 }));
      const own = await fetch(`${app.base}/projects/${String(created["id"])}`, { headers: AUTH_A });
      assert.equal(own.status, 200);
      const foreign = await fetch(`${app.base}/projects/${String(created["id"])}`, {
        headers: AUTH_B,
      });
      const missing = await fetch(`${app.base}/projects/${randomUUID()}`, { headers: AUTH_B });
      const malformed = await fetch(`${app.base}/projects/not-a-uuid`, { headers: AUTH_B });
      for (const response of [foreign, missing, malformed]) {
        assert.equal(response.status, 404);
        const { requestId: _ignored, ...body } = await json(response);
        assert.deepEqual(body, { type: "about:blank", title: "Not Found", status: 404 });
      }
    });

    test("unknown routes are a 404 problem", async () => {
      const response = await fetch(`${app.base}/nothing-here`, { headers: AUTH_A });
      assert.equal(response.status, 404);
      assert.match(response.headers.get("content-type") ?? "", /^application\/problem\+json/);
    });

    test("security headers are on successes and errors; X-Powered-By is not", async () => {
      for (const path of ["/health/live", "/nothing-here"]) {
        const response = await fetch(`${app.base}${path}`, { headers: AUTH_A });
        assert.match(response.headers.get("content-security-policy") ?? "", /default-src 'self'/);
        assert.equal(response.headers.get("x-content-type-options"), "nosniff");
        assert.equal(response.headers.get("x-frame-options"), "SAMEORIGIN");
        assert.match(response.headers.get("strict-transport-security") ?? "", /max-age=\d+/);
        assert.equal(response.headers.get("x-powered-by"), null);
      }
    });

    test("a safe inbound request ID is reused; anything else is replaced", async () => {
      const kept = await fetch(`${app.base}/health/live`, {
        headers: { "x-request-id": "edge-1234.abc_DEF" },
      });
      assert.equal(kept.headers.get("x-request-id"), "edge-1234.abc_DEF");
      for (const unsafe of ["<script>alert(1)</script>", "a".repeat(65), "id with spaces"]) {
        const replaced = await fetch(`${app.base}/health/live`, {
          headers: { "x-request-id": unsafe },
        });
        assert.match(
          replaced.headers.get("x-request-id") ?? "",
          /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
        );
      }
    });

    test("the budget query is validated strictly", async () => {
      const created = await json(await createProject({ name: "Q", budgetCents: 1 }));
      for (const query of ["", "?currency=XXX", "?currency=EUR&debug=1"]) {
        const response = await fetch(
          `${app.base}/projects/${String(created["id"])}/budget${query}`,
          { headers: AUTH_A },
        );
        assert.equal(response.status, 422, query);
      }
    });
  });

  describe(`${kind}: outbound calls`, () => {
    let upstream: Upstream;
    let app: Running;
    let behaviour: "ok" | "hang" | "fail" | "bad-contract" | "redirect" | "huge" = "ok";
    let projectId = "";

    before(async () => {
      upstream = await startUpstream((req, res) => {
        switch (behaviour) {
          case "ok":
            res.setHeader("content-type", "application/json");
            res.end(JSON.stringify({ rate: req.url === "/v1/rates/JPY" ? 150 : 0.5 }));
            return;
          case "hang":
            return; // Never answers.
          case "fail":
            res.statusCode = 500;
            res.end("internal error at db.internal:5432");
            return;
          case "bad-contract":
            res.end(JSON.stringify({ rate: "lots" }));
            return;
          case "redirect":
            // Following this would succeed; a followed redirect can lead
            // anywhere, so the client must refuse it.
            if (req.url === "/v1/after-redirect") {
              res.end(JSON.stringify({ rate: 1 }));
            } else {
              res.statusCode = 302;
              res.setHeader("location", "/v1/after-redirect");
              res.end();
            }
            return;
          case "huge":
            res.end(JSON.stringify({ rate: 1, padding: "x".repeat(100_000) }));
            return;
        }
      });
      app = await start({ ratesBaseUrl: upstream.url, upstreamTimeoutMs: 300 });
      const response = await fetch(`${app.base}/projects`, {
        method: "POST",
        headers: { ...AUTH_A, ...JSON_HEADERS },
        body: JSON.stringify({ name: "Budget", budgetCents: 10_000 }),
      });
      projectId = String((await json(response))["id"]);
    });
    after(async () => {
      await app.close();
      await upstream.close();
    });

    const budget = (currency: string, signal?: AbortSignal): Promise<Response> =>
      fetch(`${app.base}/projects/${projectId}/budget?currency=${currency}`, {
        headers: AUTH_A,
        ...(signal === undefined ? {} : { signal }),
      });

    test("a good answer is converted", async () => {
      behaviour = "ok";
      const response = await budget("JPY");
      assert.equal(response.status, 200);
      assert.deepEqual(await json(response), { currency: "JPY", amountMinor: 1_500_000 });
      assert.equal(upstream.seen.at(-1)?.path, "/v1/rates/JPY");
    });

    test("an upstream that never answers is a 504 after the deadline", async () => {
      behaviour = "hang";
      const started = performance.now();
      const response = await budget("EUR");
      const elapsed = performance.now() - started;
      assert.equal(response.status, 504);
      assert.ok(elapsed >= 280 && elapsed < 2_000, `took ${elapsed} ms`);
      await delay(50);
      assert.equal(upstream.seen.at(-1)?.aborted, true, "the upstream call was not cancelled");
    });

    test("upstream errors, bad payloads, redirects, and huge bodies are a 502", async () => {
      for (const failure of ["fail", "bad-contract", "redirect", "huge"] as const) {
        behaviour = failure;
        const response = await budget("EUR");
        assert.equal(response.status, 502, failure);
        const text = await response.text();
        assert.doesNotMatch(text, /db\.internal|after-redirect/);
      }
      // The detail goes to the log for operators instead.
      const logged = app.logs.filter((entry) => entry["event"] === "upstream_error");
      assert.equal(logged.length, 4);
      assert.match(String(logged[0]?.["errorMessage"]), /500/);
    });

    test("a client that goes away cancels the upstream call", async () => {
      behaviour = "hang";
      const logged = app.logs.length;
      const client = new AbortController();
      const arrived = upstream.nextRequest();
      const pending = budget("GBP", client.signal).catch((error: unknown) => error);
      await arrived;
      client.abort();
      assert.ok((await pending) instanceof Error);
      await delay(100);
      // Well before the 300 ms deadline: the abort came from the client.
      assert.equal(upstream.seen.at(-1)?.aborted, true);
      // A client hanging up is neither a server nor an upstream error.
      assert.deepEqual(
        app.logs.slice(logged).filter((entry) => entry["event"] !== "request"),
        [],
      );
    });
  });

  describe(`${kind}: unexpected errors`, () => {
    let app: Running;
    before(async () => {
      app = await start({ store: new FailingStore() });
    });
    after(async () => {
      await app.close();
    });

    test("sync and async failures are a bare 500; the log keeps the detail", async () => {
      const id = randomUUID();
      for (const path of [`/projects/${id}`, `/projects/${id}/budget?currency=EUR`]) {
        const response = await fetch(`${app.base}${path}`, {
          headers: { ...AUTH_A, "x-request-id": "trace-500" },
        });
        assert.equal(response.status, 500, path);
        const text = await response.text();
        assert.doesNotMatch(text, /s3cret|db\.internal|at .*\.js/);
        assert.deepEqual(JSON.parse(text), {
          type: "about:blank",
          title: "Internal Server Error",
          status: 500,
          requestId: "trace-500",
        });
      }
      const logged = app.logs.filter((entry) => entry["event"] === "unhandled_error");
      assert.equal(logged.length, 2);
      for (const entry of logged) {
        assert.equal(entry["requestId"], "trace-500");
        assert.match(String(entry["stack"]), /s3cret/);
      }
    });
  });
}
