import { test, before } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync, readdirSync, rmSync, existsSync } from "node:fs";
import { join } from "node:path";
import { gzipTotal } from "../scripts/check-budget.mjs";

const SENTINEL = "super-secret-sentinel-value-123";
const PUBLIC = "https://api.example.test";
const vite = join("node_modules", ".bin", process.platform === "win32" ? "vite.cmd" : "vite");

function build(env) {
  rmSync("dist", { recursive: true, force: true });
  execFileSync(vite, ["build"], { env: { ...process.env, ...env }, stdio: "pipe", shell: process.platform === "win32" });
}
const bundle = () => readdirSync("dist/assets").filter((f) => f.endsWith(".js")).map((f) => readFileSync(join("dist/assets", f), "utf8")).join("\n");

before(() => build({ SECRET_TOKEN: SENTINEL, VITE_API_BASE: PUBLIC }));

test("a VITE_-prefixed variable is embedded in the bundle, so it must be public", () => {
  assert.ok(bundle().includes(PUBLIC));
});

test("a variable without the prefix is not exposed, even though the code reads it", () => {
  assert.ok(!bundle().includes(SENTINEL));
  const html = readFileSync("dist/index.html", "utf8");
  assert.ok(!html.includes(SENTINEL));
});

test("the pitfall is real: prefixing a secret with VITE_ would publish it", () => {
  build({ VITE_API_BASE: SENTINEL });
  assert.ok(bundle().includes(SENTINEL));
  build({ SECRET_TOKEN: SENTINEL, VITE_API_BASE: PUBLIC });
});

test("output has no inline scripts, so a strict script-src 'self' CSP works", () => {
  const html = readFileSync("dist/index.html", "utf8");
  const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)];
  assert.ok(scripts.length >= 1);
  for (const [, attrs, body] of scripts) {
    assert.match(attrs, /\bsrc="\/assets\//);
    assert.equal(body.trim(), "");
  }
  assert.ok(!/\son\w+=/i.test(html));
});

test("assets are fingerprinted so they can be cached as immutable", () => {
  const files = readdirSync("dist/assets");
  assert.ok(files.length >= 2);
  for (const f of files) assert.match(f, /-[A-Za-z0-9_-]{6,}\.(js|css)$/);
});

test("lazy import produces a separate chunk", () => {
  const chunks = readdirSync("dist/assets").filter((f) => f.endsWith(".js"));
  assert.ok(chunks.length >= 2, chunks.join(","));
  assert.ok(chunks.some((f) => f.startsWith("Settings-")));
});

test("source maps are not published by default and a manifest is written", () => {
  assert.ok(!readdirSync("dist/assets").some((f) => f.endsWith(".map")));
  assert.ok(existsSync("dist/.vite/manifest.json"));
});

test("initial JavaScript stays inside the 170 KB gzip budget", () => {
  assert.ok(gzipTotal("dist/assets", ".js") <= 170 * 1024);
});

test("the budget script exits non-zero when the limit is exceeded, so the check can fail", () => {
  assert.throws(() => execFileSync("node", ["scripts/check-budget.mjs", "1024"], { stdio: "pipe" }));
  execFileSync("node", ["scripts/check-budget.mjs"], { stdio: "pipe" });
});
