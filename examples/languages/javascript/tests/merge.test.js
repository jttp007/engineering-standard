import { test } from "node:test";
import assert from "node:assert/strict";
import { safeMerge, unsafeMerge } from "../src/merge.js";

const hostile = JSON.parse('{"__proto__": {"polluted": "yes"}, "role": "viewer"}');

test("the unsafe merge pollutes Object.prototype (the failure being guarded)", () => {
  try {
    unsafeMerge({}, hostile);
    assert.equal(/** @type {any} */ ({}).polluted, "yes");
  } finally {
    delete (/** @type {any} */ (Object.prototype).polluted);
  }
  assert.equal(/** @type {any} */ ({}).polluted, undefined);
});

test("safeMerge ignores dangerous keys and leaves the prototype alone", () => {
  const merged = safeMerge({ role: "member", theme: "dark" }, hostile);
  assert.equal(/** @type {any} */ ({}).polluted, undefined);
  assert.equal(merged["role"], "viewer");
  assert.equal(merged["theme"], "dark");
  assert.equal(Object.getPrototypeOf(merged), null);
  assert.equal(Object.hasOwn(merged, "__proto__"), false);
});
