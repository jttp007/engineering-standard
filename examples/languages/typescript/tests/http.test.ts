import { test } from "node:test";
import assert from "node:assert/strict";
import { fetchJson } from "../src/http.ts";

const json = (body: string, init: ResponseInit = {}) => new Response(body, { status: 200, ...init });

test("returns parsed JSON within the limit", async () => {
  const value = await fetchJson("https://x.test", { timeoutMs: 1000, maxBytes: 100 }, async () => json('{"a":1}'));
  assert.deepEqual(value, { a: 1 });
});

test("rejects a body larger than the limit even without a content-length header", async () => {
  await assert.rejects(fetchJson("https://x.test", { timeoutMs: 1000, maxBytes: 10 }, async () => json("x".repeat(50))), /too large/);
});

test("rejects a non-2xx status", async () => {
  await assert.rejects(fetchJson("https://x.test", { timeoutMs: 1000, maxBytes: 100 }, async () => json("", { status: 503 })), /503/);
});

test("aborts when the deadline passes", async () => {
  const slow: typeof fetch = (_url, init) => new Promise((_resolve, reject) => {
    init?.signal?.addEventListener("abort", () => reject(init.signal?.reason));
  });
  // AbortSignal.timeout() timers do not keep the process alive; a real socket would. Hold the loop open here.
  const keepAlive = setTimeout(() => {}, 2000);
  try {
    await assert.rejects(fetchJson("https://x.test", { timeoutMs: 20, maxBytes: 100 }, slow));
  } finally {
    clearTimeout(keepAlive);
  }
});
