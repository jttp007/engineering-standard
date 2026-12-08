import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_DESTINATION, safeDestination } from "../../src/lib/safe-redirect.ts";

test("keeps a same-site path and its query", () => {
  assert.equal(safeDestination("/projects/7b2e?tab=budget"), "/projects/7b2e?tab=budget");
});

test("normalises dot segments and drops the fragment", () => {
  assert.equal(safeDestination("/a/../projects#top"), "/projects");
});

for (const value of [
  "//evil.example/path",
  "/\\evil.example",
  "https://evil.example/",
  "javascript:alert(1)",
  "projects/7b2e",
  "/projects\nSet-Cookie: x=1",
  "/projects\u0000",
  "",
  "/" + "a".repeat(200),
]) {
  test(`refuses ${JSON.stringify(value.slice(0, 40))}`, () => {
    assert.equal(safeDestination(value), DEFAULT_DESTINATION);
  });
}

for (const value of [undefined, null, ["/projects"], 5]) {
  test(`refuses a non-string value: ${JSON.stringify(value)}`, () => {
    assert.equal(safeDestination(value), DEFAULT_DESTINATION);
  });
}
