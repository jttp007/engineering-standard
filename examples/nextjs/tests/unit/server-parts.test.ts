import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { loadConfig } from "../../lib/config.ts";
import { formatBudget } from "../../lib/format.ts";
import { json, problem } from "../../lib/http.ts";
import { hashPassword, verifyPassword } from "../../lib/passwords.ts";
import { createLimiter } from "../../lib/rate-limit.ts";
import { createSessionStore } from "../../lib/session-store.ts";

describe("createLimiter", () => {
  test("allows the limit, refuses the next hit, and allows again in a new window", () => {
    const limiter = createLimiter(3, 1000);
    assert.deepEqual([1, 2, 3, 4].map(() => limiter.hit("k", 0)), [true, true, true, false]);
    assert.equal(limiter.hit("k", 999), false);
    assert.equal(limiter.hit("k", 1000), true);
  });

  test("counts keys separately and reset clears one key", () => {
    const limiter = createLimiter(1, 1000);
    assert.equal(limiter.hit("a", 0), true);
    assert.equal(limiter.hit("b", 0), true);
    assert.equal(limiter.hit("a", 1), false);
    limiter.reset("a");
    assert.equal(limiter.hit("a", 2), true);
    assert.equal(limiter.hit("b", 2), false);
  });
});

describe("passwords", () => {
  const hash = hashPassword("correct horse battery staple", "salt-1");

  test("verifies the right password and refuses a wrong one or another salt", () => {
    assert.equal(verifyPassword("correct horse battery staple", "salt-1", hash), true);
    assert.equal(verifyPassword("correct horse battery stapler", "salt-1", hash), false);
    assert.equal(verifyPassword("correct horse battery staple", "salt-2", hash), false);
  });

  test("returns false, without throwing, for a stored hash of the wrong length", () => {
    assert.equal(verifyPassword("anything", "salt-1", "abcd"), false);
  });
});

describe("createSessionStore", () => {
  test("finds a session by its token until it expires, then forgets it", () => {
    const store = createSessionStore(1000);
    const { token, expiresAt } = store.create("alice", 0);
    assert.equal(expiresAt, 1000);
    assert.match(token, /^[A-Za-z0-9_-]{43}$/);
    assert.deepEqual(store.find(token, 999), { userId: "alice", expiresAt: 1000 });
    assert.equal(store.find(token, 1000), null);
    assert.equal(store.find(token, 0), null, "an expired session is deleted, not only hidden");
  });

  test("issues a different token each time", () => {
    const store = createSessionStore(1000);
    assert.notEqual(store.create("alice", 0).token, store.create("alice", 0).token);
  });

  test("refuses missing, malformed and altered tokens", () => {
    const store = createSessionStore(1000);
    const { token } = store.create("alice", 0);
    const altered = (token[0] === "A" ? "B" : "A") + token.slice(1);
    for (const candidate of [undefined, "", "short", token + "x", altered]) {
      assert.equal(store.find(candidate, 1), null, String(candidate));
    }
  });

  test("revoke ends a session at once", () => {
    const store = createSessionStore(1000);
    const { token } = store.create("alice", 0);
    store.revoke(token);
    assert.equal(store.find(token, 1), null);
    store.revoke(undefined);
  });
});

describe("loadConfig", () => {
  test("accepts an https origin, and http only on localhost", () => {
    assert.deepEqual(loadConfig({ APP_ORIGIN: "https://projects.example.com" }), { appOrigin: "https://projects.example.com" });
    assert.deepEqual(loadConfig({ APP_ORIGIN: "http://localhost:3100" }), { appOrigin: "http://localhost:3100" });
    assert.deepEqual(loadConfig({ APP_ORIGIN: "http://127.0.0.1:3100" }), { appOrigin: "http://127.0.0.1:3100" });
  });

  const refused: Array<[string | undefined, RegExp]> = [
    [undefined, /APP_ORIGIN is required/],
    ["", /APP_ORIGIN is required/],
    ["projects.example.com", /absolute URL/],
    ["https://projects.example.com/", /origin only/],
    ["https://projects.example.com/app", /origin only/],
    ["http://projects.example.com", /https outside localhost/],
  ];
  for (const [value, message] of refused) {
    test(`refuses ${JSON.stringify(value)}`, () => {
      assert.throws(() => loadConfig({ APP_ORIGIN: value }), message);
    });
  }
});

describe("HTTP helpers", () => {
  test("problem() sends problem details that are never cached", async () => {
    const response = problem(422, "Invalid", { errors: { name: "x" } });
    assert.equal(response.status, 422);
    assert.equal(response.headers.get("content-type"), "application/problem+json");
    assert.equal(response.headers.get("cache-control"), "no-store");
    assert.deepEqual(await response.json(), { type: "about:blank", title: "Invalid", status: 422, errors: { name: "x" } });
  });

  test("json() marks personal data private", () => {
    const response = json(200, { ok: true }, { Location: "/x" });
    assert.equal(response.headers.get("cache-control"), "private, no-store");
    assert.equal(response.headers.get("location"), "/x");
  });
});

test("formatBudget formats minor units as US dollars", () => {
  assert.equal(formatBudget(1_250_000), "$12,500.00");
  assert.equal(formatBudget(7), "$0.07");
});
