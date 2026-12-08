import { mount } from "@vue/test-utils";
import { describe, expect, test } from "vitest";
import SafeHtml from "../../src/components/SafeHtml.vue";
import { sanitizeHtml } from "../../src/sanitize.ts";

describe("sanitizeHtml", () => {
  test("keeps the allowed formatting and links", () => {
    expect(sanitizeHtml('<p>Budget <strong>approved</strong>, see <a href="https://example.com/x">the plan</a>.</p>')).toBe(
      '<p>Budget <strong>approved</strong>, see <a href="https://example.com/x">the plan</a>.</p>',
    );
  });

  test.each([
    ['<img src=x onerror="alert(1)">', ""],
    ["<script>alert(1)</script><p>ok</p>", "<p>ok</p>"],
    ['<a href="javascript:alert(1)">x</a>', "<a>x</a>"],
    ['<a href="data:text/html,<script>alert(1)</script>">x</a>', "<a>x</a>"],
    ['<p style="position:fixed" class="x" onclick="alert(1)">ok</p>', "<p>ok</p>"],
    ['<iframe src="https://evil.example"></iframe>', ""],
    ['<svg><g onload="alert(1)"></g></svg>', ""],
    ['<form action="https://evil.example"><input name="password"></form>', ""],
    // Narrower than DOMPurify's default URL rule, which allows these schemes.
    ['<a href="ftp://files.example/x">x</a>', "<a>x</a>"],
    ['<a href="tel:+15550100">x</a>', "<a>x</a>"],
  ])("removes %s", (input, expected) => {
    expect(sanitizeHtml(input)).toBe(expected);
  });
});

test("SafeHtml renders only the sanitized markup", () => {
  const wrapper = mount(SafeHtml, { props: { html: '<p>Hi <img src=x onerror="window.pwned=1"></p>' } });
  expect(wrapper.html()).toBe('<div class="rich-text">\n  <p>Hi </p>\n</div>');
});
