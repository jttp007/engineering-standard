import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { before, test } from "node:test";

// Build once with a public VITE_ variable and a secret that is not prefixed, then read the output.
const outDir = mkdtempSync(join(tmpdir(), "vue-build-"));
let files: string[] = [];
let js = "";
let html = "";

before(() => {
  execFileSync(process.execPath, ["node_modules/vite/bin/vite.js", "build", "--outDir", outDir, "--emptyOutDir"], {
    env: { ...process.env, VITE_API_BASE: "/public-api-base", DATABASE_PASSWORD: "secret-that-must-not-ship" },
    stdio: "pipe",
  });
  files = readdirSync(join(outDir, "assets"));
  js = files.filter((file) => file.endsWith(".js")).map((file) => readFileSync(join(outDir, "assets", file), "utf8")).join("\n");
  html = readFileSync(join(outDir, "index.html"), "utf8");
});

test("only VITE_ variables reach the bundle", () => {
  assert.ok(js.includes("/public-api-base"), "the VITE_ value is inlined");
  assert.ok(!js.includes("secret-that-must-not-ship"), "an unprefixed variable is not");
  assert.ok(!js.includes("DATABASE_PASSWORD"));
});

test("no source maps are published", () => {
  assert.deepEqual(files.filter((file) => file.endsWith(".map")), []);
  assert.ok(!js.includes("sourceMappingURL"));
});

test("asset names carry a content hash, so they can be cached as immutable", () => {
  for (const file of files) assert.match(file, /^index-[A-Za-z0-9_-]{8}\.(js|css)$/);
});

test("index.html has no inline script or style, so a strict CSP needs no exceptions", () => {
  assert.doesNotMatch(html, /<script(?![^>]*\bsrc=)[^>]*>/);
  assert.doesNotMatch(html, /<style\b/);
  assert.doesNotMatch(html, /\sstyle=/);
});

test("the runtime-only Vue build is used: templates were compiled at build time, no eval", () => {
  // The full build carries the template compiler, which builds render functions with
  // Function("Vue", code) and so needs CSP 'unsafe-eval'. Zod 4 carries a guarded probe,
  // Function(""), inside try/catch; that empty form is the only one allowed here.
  const calls = [...js.matchAll(/\bFunction\(([^)]*)\)/g)].map((match) => match[1]!.trim());
  assert.deepEqual(calls.filter((args) => !/^(``|""|'')$/.test(args)), []);
  assert.ok(!/\beval\(/.test(js), "no eval in the bundle");
});
