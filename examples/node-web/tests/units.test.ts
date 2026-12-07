import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { describe, test } from "node:test";

import type { Request, Response } from "express";

import { rateLimitByIp } from "../src/express/rate-limit.ts";
import { authenticate, hashToken } from "../src/shared/auth.ts";
import { ConfigError, loadConfig } from "../src/shared/config.ts";
import { exposedClientStatus, issuesToErrors } from "../src/shared/problems.ts";
import { CapacityError, ProjectStore, StoreClosedError } from "../src/shared/projects.ts";
import { TOKEN_A, tokenTable } from "./helpers.ts";

const DIGEST = hashToken("a-very-long-api-token-value-123");
const VALID_ENV = {
  PORT: "8080",
  RATES_URL: "https://rates.example.com/v1",
  API_TOKENS: `tenant-a:alice:${DIGEST}`,
};

describe("authenticate", () => {
  test("accepts a known bearer token", () => {
    assert.deepEqual(authenticate(`Bearer ${TOKEN_A}`, tokenTable()), {
      tenantId: "tenant-a",
      userId: "alice",
    });
  });

  test("rejects anything else", () => {
    for (const header of [
      undefined,
      "",
      TOKEN_A,
      `bearer ${TOKEN_A}`,
      `Bearer ${TOKEN_A} `,
      `Bearer  ${TOKEN_A}`,
      `Bearer ${TOKEN_A}x`,
      "Bearer short",
      `Bearer ${"a".repeat(600)}`,
    ]) {
      assert.equal(authenticate(header, tokenTable()), undefined, String(header));
    }
  });
});

describe("loadConfig", () => {
  test("parses values and applies defaults", () => {
    const config = loadConfig(VALID_ENV);
    assert.equal(config.port, 8080);
    assert.equal(config.host, "127.0.0.1");
    assert.equal(config.ratesBaseUrl.href, "https://rates.example.com/v1/");
    assert.deepEqual(config.tokens.get(DIGEST), { tenantId: "tenant-a", userId: "alice" });
    assert.equal(config.trustedProxyHops, 0);
    assert.equal(config.upstreamTimeoutMs, 2_000);
    assert.equal(config.bodyLimitBytes, 16_384);
    assert.equal(config.shutdownGraceMs, 10_000);
  });

  test("plain http is allowed only for loopback", () => {
    assert.equal(
      loadConfig({ ...VALID_ENV, RATES_URL: "http://127.0.0.1:9000/" }).ratesBaseUrl.port,
      "9000",
    );
    assert.throws(() => loadConfig({ ...VALID_ENV, RATES_URL: "http://rates.example.com/" }), {
      name: "ConfigError",
      variables: ["RATES_URL"],
    });
  });

  test("rejects bad values and names every bad variable", () => {
    const cases: [Record<string, string>, string[]][] = [
      [{ PORT: "80a" }, ["PORT"]],
      [{ PORT: "65536" }, ["PORT"]],
      [{ PORT: "-1" }, ["PORT"]],
      [{ RATES_URL: "https://user:pass@rates.example.com/" }, ["RATES_URL"]],
      [{ RATES_URL: "ftp://rates.example.com/" }, ["RATES_URL"]],
      [{ API_TOKENS: "" }, ["API_TOKENS"]],
      [{ API_TOKENS: "tenant-a:alice:not-a-digest" }, ["API_TOKENS"]],
      [{ TRUST_PROXY_HOPS: "9" }, ["TRUST_PROXY_HOPS"]],
      [{ UPSTREAM_TIMEOUT_MS: "0" }, ["UPSTREAM_TIMEOUT_MS"]],
      [{ PORT: "x", BODY_LIMIT_BYTES: "1e9" }, ["BODY_LIMIT_BYTES", "PORT"]],
    ];
    for (const [change, names] of cases) {
      assert.throws(() => loadConfig({ ...VALID_ENV, ...change }), (error: unknown) => {
        assert.ok(error instanceof ConfigError);
        assert.deepEqual(error.variables, names);
        return true;
      });
    }
    const missing = { ...VALID_ENV } as Record<string, string | undefined>;
    delete missing["API_TOKENS"];
    assert.throws(() => loadConfig(missing), { variables: ["API_TOKENS"] });
  });

  test("the error message never contains a value", () => {
    const secret = "tenant-a:alice:SECRET-TOKEN-NOT-A-DIGEST";
    try {
      loadConfig({ ...VALID_ENV, API_TOKENS: secret });
      assert.fail("expected a ConfigError");
    } catch (error) {
      assert.ok(error instanceof ConfigError);
      assert.equal(error.message, "invalid configuration: API_TOKENS");
      assert.doesNotMatch(JSON.stringify(error) + String(error.stack), /SECRET/);
    }
  });
});

describe("problem helpers", () => {
  test("pointers follow RFC 6901 escaping", () => {
    assert.deepEqual(
      issuesToErrors([
        { message: "m1", path: ["a/b", "c~d", 0] },
        { message: "m2", path: [{ key: "e" }] },
        { message: "m3" },
      ]),
      [
        { pointer: "/a~1b/c~0d/0", detail: "m1" },
        { pointer: "/e", detail: "m2" },
        { pointer: "", detail: "m3" },
      ],
    );
  });

  test("at most 20 field errors are returned", () => {
    const issues = Array.from({ length: 1_000 }, (_, i) => ({ message: "bad", path: [i] }));
    assert.equal(issuesToErrors(issues).length, 20);
  });

  test("only exposed 4xx errors keep their status", () => {
    assert.equal(exposedClientStatus({ status: 413, expose: true }), 413);
    assert.equal(exposedClientStatus({ status: 413 }), undefined);
    assert.equal(exposedClientStatus({ status: 503, expose: true }), undefined);
    assert.equal(exposedClientStatus({ status: "400", expose: true }), undefined);
    assert.equal(exposedClientStatus(new Error("x")), undefined);
    assert.equal(exposedClientStatus(null), undefined);
  });
});

describe("rateLimitByIp", () => {
  function harness(options: Parameters<typeof rateLimitByIp>[0]) {
    const limiter = rateLimitByIp(options);
    return (ip: string): { status: number; retryAfter?: string } => {
      const result: { status: number; retryAfter?: string } = { status: 200 };
      const res = {
        locals: {},
        status(code: number) {
          result.status = code;
          return res;
        },
        set(name: string, value: string) {
          if (name === "Retry-After") {
            result.retryAfter = value;
          }
          return res;
        },
        type() {
          return res;
        },
        json() {
          return res;
        },
      };
      limiter({ ip } as Request, res as unknown as Response, () => undefined);
      return result;
    };
  }

  test("counts per client and resets after the window", () => {
    let now = 1_000_000;
    const hit = harness({ limit: 2, windowMs: 10_000, now: () => now });
    assert.deepEqual(
      [hit("a"), hit("a"), hit("b")].map((r) => r.status),
      [200, 200, 200],
    );
    assert.deepEqual(hit("a"), { status: 429, retryAfter: "10" });
    now += 4_500;
    assert.deepEqual(hit("a"), { status: 429, retryAfter: "6" });
    now += 5_500;
    assert.equal(hit("a").status, 200);
  });

  test("memory is bounded: the oldest client is forgotten", () => {
    const hit = harness({ limit: 1, windowMs: 60_000, maxClients: 2 });
    assert.equal(hit("a").status, 200);
    assert.equal(hit("a").status, 429);
    hit("b");
    hit("c"); // The table is full, so "a" is dropped.
    assert.equal(hit("a").status, 200);
  });
});

describe("ProjectStore", () => {
  const alice = { tenantId: "tenant-a", userId: "alice" };

  test("refuses to grow past its capacity", () => {
    const store = new ProjectStore(2);
    store.create(alice, { name: "one", budgetCents: 1 });
    store.create(alice, { name: "two", budgetCents: 2 });
    assert.throws(() => store.create(alice, { name: "three", budgetCents: 3 }), CapacityError);
  });

  test("refuses work once closed", () => {
    const store = new ProjectStore();
    const project = store.create(alice, { name: "one", budgetCents: 1 });
    store.close();
    assert.throws(() => store.findForTenant("tenant-a", project.id), StoreClosedError);
  });
});

describe("installed dependencies", () => {
  test("body-parser includes the fix for CVE-2026-111181 (2.4.0 or newer)", () => {
    // Resolve it the way Express does, in case a nested copy is installed.
    const fromExpress = createRequire(createRequire(import.meta.url).resolve("express"));
    const { version } = fromExpress("body-parser/package.json") as { version: string };
    const [major = 0, minor = 0] = version.split(".").map(Number);
    assert.ok(major > 2 || (major === 2 && minor >= 4), `body-parser ${version}`);
  });
});
