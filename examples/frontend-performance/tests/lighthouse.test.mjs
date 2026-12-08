import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { audit, launchChrome, startServer } from "./lighthouse-support.mjs";

// Lighthouse 13 with its desktop configuration and simulated throttling. Scores vary a little between runs, so the checks rest
// mostly on pass/fail audits and on wide margins.
let server;
let chrome;
const reports = {};

before(async () => {
  const started = await startServer();
  server = started.server;
  chrome = await launchChrome();
  for (const page of ["good", "unsized", "lazy-hero"]) reports[page] = await audit(chrome, `${started.origin}/${page}`);
});
after(async () => {
  await chrome?.kill();
  server?.close();
});

const score = (page, id) => reports[page].audits[id].score;
const urls = (page, id) => JSON.stringify(reports[page].audits[id].details ?? {});

test("the good page passes the image, discovery and layout checks with a high score", () => {
  const metric = (id) => Math.round(reports.good.audits[id].numericValue);
  const summary = ["first-contentful-paint", "largest-contentful-paint", "speed-index", "total-blocking-time"].map((id) => `${id} ${metric(id)}`).join(", ");
  assert.ok(reports.good.categories.performance.score >= 0.9, `score ${reports.good.categories.performance.score}: ${summary}`);
  assert.equal(score("good", "unsized-images"), 1);
  assert.equal(score("good", "lcp-discovery-insight"), 1);
  assert.equal(score("good", "image-delivery-insight"), 1);
  assert.ok(reports.good.audits["cumulative-layout-shift"].numericValue < 0.01);
  assert.equal(reports.good.audits["total-blocking-time"].numericValue, 0);
});

test("an image without width and height is flagged", () => {
  assert.ok(score("unsized", "unsized-images") < 1);
  assert.match(urls("unsized", "unsized-images"), /hero\.png/);
});

test("a lazy-loaded LCP image and a synchronous script in the head are flagged", () => {
  assert.equal(score("lazy-hero", "lcp-discovery-insight"), 0);
  assert.match(urls("lazy-hero", "render-blocking-insight"), /blocking\.js/);
  const blocking = (page) => reports[page].audits["render-blocking-insight"].metricSavings?.FCP ?? 0;
  assert.ok(blocking("lazy-hero") > blocking("good") + 150, `${blocking("lazy-hero")} vs ${blocking("good")}`);
});

test("one small external stylesheet still counts as render-blocking", () => {
  // Inlining it would need 'unsafe-inline' or a hash in style-src; the example keeps the strict CSP
  // and accepts the cost Lighthouse estimates.
  assert.match(urls("good", "render-blocking-insight"), /styles\.css/);
  assert.doesNotMatch(urls("good", "render-blocking-insight"), /app\.js/);
});
