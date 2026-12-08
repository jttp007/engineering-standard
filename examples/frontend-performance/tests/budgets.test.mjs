import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { checkBudgets } from "../scripts/check-budgets.mjs";

function fixture(config, files) {
  const dir = mkdtempSync(join(tmpdir(), "budgets-"));
  for (const [name, content] of Object.entries(files)) writeFileSync(join(dir, name), content);
  writeFileSync(join(dir, "budgets.json"), JSON.stringify(config));
  return join(dir, "budgets.json");
}
const limits = { content: { javascriptKb: 1, cssKb: 1, largestImageKb: 2 } };
// Random bytes do not compress, so their gzip size is about their raw size.
const noise = (kb) => Buffer.from(Array.from({ length: kb * 1024 }, () => Math.floor(Math.random() * 256)));

test("the example's own routes are within budget", () => {
  const { problems, report } = checkBudgets(new URL("../budgets.json", import.meta.url).pathname);
  assert.deepEqual(problems, []);
  assert.ok(report[0].js > 0 && report[0].css > 0 && report[0].image > 0);
});

test("JavaScript is measured compressed: a large but repetitive file can pass", () => {
  const path = fixture({ routes: { r: { type: "content", javascript: ["a.js"] } }, limits }, { "a.js": "x".repeat(50_000) });
  assert.deepEqual(checkBudgets(path).problems, []);
});

test("each kind of excess is reported with the route and the numbers", () => {
  const path = fixture(
    { routes: { home: { type: "content", javascript: ["a.js", "b.js"], css: ["a.css"], images: ["small.png", "big.png"] } }, limits },
    { "a.js": noise(1), "b.js": noise(1), "a.css": noise(2), "small.png": noise(1), "big.png": noise(3) },
  );
  const { problems } = checkBudgets(path);
  assert.equal(problems.length, 3);
  assert.match(problems[0], /^home: JavaScript 2\.\d KB > 1 KB$/);
  assert.match(problems[1], /^home: CSS 2\.\d KB > 1 KB$/);
  assert.match(problems[2], /^home: largest image 3\.0 KB > 2 KB$/);
});

test("an unknown route type is a problem, not a pass", () => {
  const path = fixture({ routes: { r: { type: "landing", javascript: [] } }, limits }, {});
  assert.deepEqual(checkBudgets(path).problems, ['r: unknown route type "landing"']);
});

test("the command exits non-zero when a budget is exceeded, so CI fails", () => {
  const path = fixture({ routes: { r: { type: "content", javascript: ["a.js"] } }, limits }, { "a.js": noise(4) });
  const script = new URL("../scripts/check-budgets.mjs", import.meta.url).pathname;
  assert.throws(() => execFileSync(process.execPath, [script, path], { stdio: "pipe" }), (error) => error.status === 1 && /JavaScript/.test(String(error.stderr)));
  assert.match(execFileSync(process.execPath, [script, new URL("../budgets.json", import.meta.url).pathname], { encoding: "utf8" }), /^good: JS /);
});
