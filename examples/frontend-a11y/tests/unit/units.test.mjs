import assert from "node:assert/strict";
import { test } from "node:test";
import { escapeHtml } from "../../src/html.mjs";
import { safeRedirect } from "../../src/redirect.mjs";
import { MESSAGES, validateSignup } from "../../src/validate.mjs";

test("escapeHtml encodes text and attribute metacharacters", () => {
  assert.equal(escapeHtml(`<img src=x onerror="a()">&'`), "&lt;img src=x onerror=&quot;a()&quot;&gt;&amp;&#39;");
});

test("safeRedirect allows same-origin paths and rejects everything else", () => {
  for (const ok of ["/", "/list", "/list?state=empty", "/a/b#c"]) assert.equal(safeRedirect(ok), ok);
  const bad = [
    "https://evil.test/",
    "//evil.test/",
    "/\\evil.test",
    "/\\/evil.test",
    "javascript:alert(1)",
    "evil.test",
    "/list\r\nSet-Cookie: x=1",
    "/ok\u0000",
    "",
    null,
    undefined,
    42,
    "/" + "a".repeat(3000),
  ];
  for (const value of bad) assert.equal(safeRedirect(value, "/home"), "/home", String(value));
});

test("validateSignup reports each rule and never marks a bad input valid", () => {
  assert.deepEqual(validateSignup({}).errors, {
    name: MESSAGES.nameRequired,
    email: MESSAGES.emailRequired,
    password: MESSAGES.passwordRequired,
  });
  const result = validateSignup({ name: " Ada ", email: "ada@example", password: "short" });
  assert.equal(result.values.name, "Ada");
  assert.equal(result.errors.email, MESSAGES.emailFormat);
  assert.equal(result.errors.password, MESSAGES.passwordLength);
  assert.equal(validateSignup({ name: "Ada", email: "ada@example.test", password: "correct horse battery" }).valid, true);
});
