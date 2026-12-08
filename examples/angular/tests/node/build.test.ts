import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { before, test } from "node:test";
import { HASHED } from "../../server.ts";

// A production build into a temporary folder, then checks on what would be deployed.
const outDir = mkdtempSync(join(tmpdir(), "angular-build-"));
const browser = join(outDir, "browser");
let files: string[] = [];
let js = "";
let html = "";

before(() => {
  execFileSync(process.execPath, ["node_modules/@angular/cli/bin/ng.js", "build", "--output-path", outDir], { stdio: "pipe" });
  files = readdirSync(browser);
  js = files.filter((file) => file.endsWith(".js")).map((file) => readFileSync(join(browser, file), "utf8")).join("\n");
  html = readFileSync(join(browser, "index.html"), "utf8");
});

test("no source maps are published", () => {
  assert.deepEqual(files.filter((file) => file.endsWith(".map")), []);
  assert.ok(!js.includes("sourceMappingURL"));
});

test("every script and style name carries a content hash the host can cache as immutable", () => {
  const assets = files.filter((file) => /\.(js|css)$/.test(file));
  assert.ok(assets.length > 3);
  for (const file of assets) assert.match(file, HASHED);
});

test("index.html has no inline script, style or event handler, so the CSP needs no exceptions", () => {
  // Angular's critical CSS inlining (on by default) adds an inline <style> and an inline <script>
  // that switches the stylesheet from media="print" to "all"; the CSP blocks both, so angular.json
  // turns it off.
  assert.doesNotMatch(html, /<script(?![^>]*\bsrc=)[^>]*>/);
  assert.doesNotMatch(html, /<style\b/);
  assert.doesNotMatch(html, /\s(style|on[a-z]+)=/);
});

test("templates were compiled ahead of time: no JIT compiler, no eval", () => {
  // The JIT compiler builds code with new Function(...args). Zod 4 carries a guarded empty
  // probe, Function(``), that z.config({ jitless: true }) stops from running; it is the only call.
  const calls = [...js.matchAll(/\bFunction\(([^)]*)\)/g)].map((match) => match[1]!.trim());
  assert.deepEqual(calls.filter((args) => !/^(``|""|'')$/.test(args)), []);
  assert.ok(!/\beval\(/.test(js));
  assert.ok(!js.includes("JIT compilation failed"));
});

test("the initial bundle stays inside the budget and each route is its own chunk", () => {
  const initial = /<script src="([^"]+)"/g;
  const size = [...html.matchAll(initial)].reduce((total, match) => total + statSync(join(browser, match[1]!)).size, 0);
  assert.ok(size > 0 && size < 300_000, `initial script is ${size} bytes`);
  const chunks = files.filter((file) => file.startsWith("chunk-"));
  assert.ok(chunks.length >= 4, "the four routes are lazy-loaded");
});
