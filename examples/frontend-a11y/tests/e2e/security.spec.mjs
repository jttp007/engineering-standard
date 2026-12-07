import { expect, test } from "@playwright/test";

test("security headers are present on HTML and static responses", async ({ request }) => {
  for (const path of ["/signup", "/static/app.js", "/list?state=error"]) {
    const headers = (await request.get(path)).headers();
    expect(headers["content-security-policy"], path).toContain("script-src 'self'");
    expect(headers["content-security-policy"], path).toContain("frame-ancestors 'none'");
    expect(headers["content-security-policy"], path).toContain("object-src 'none'");
    expect(headers["x-content-type-options"], path).toBe("nosniff");
    expect(headers["referrer-policy"], path).toBe("strict-origin-when-cross-origin");
  }
});

test("CSP blocks an inline script that has no nonce or hash", async ({ page }) => {
  const messages = [];
  page.on("console", (m) => messages.push(m.text()));
  await page.goto("/fixtures/csp-demo");
  expect(await page.evaluate(() => window.__inlineScriptRan)).toBeUndefined();
  expect(messages.join("\n")).toMatch(/Content Security Policy/);
});

test("user-controlled text is encoded, so markup in a name is shown as text and never runs", async ({ page }) => {
  const payload = `<img src=x onerror="window.__xss=1"><script>window.__xss=1</script>`;
  await page.goto(`/welcome?${new URLSearchParams({ name: payload, next: "/list" })}`);
  expect(await page.evaluate(() => window.__xss)).toBeUndefined();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(`Welcome, ${payload}`);
  await expect(page.locator("main img")).toHaveCount(0);
});

test("attribute-context injection through the redirect target is neutralized", async ({ page }) => {
  const next = `/list" onfocus="window.__xss=1" autofocus="`;
  await page.goto(`/welcome?${new URLSearchParams({ name: "Ada", next })}`);
  const link = page.getByRole("link", { name: "Continue" });
  await expect(link).toHaveAttribute("href", /^\/list/);
  expect(await link.getAttribute("onfocus")).toBeNull();
  expect(await page.evaluate(() => window.__xss)).toBeUndefined();
});

for (const next of ["https://evil.test/", "//evil.test/", "/\\evil.test", "javascript:alert(1)"]) {
  test(`open redirect is refused for next=${next}`, async ({ page }) => {
    await page.goto(`/welcome?${new URLSearchParams({ name: "Ada", next })}`);
    await expect(page.getByRole("link", { name: "Continue" })).toHaveAttribute("href", "/list");
  });
}

test("the signup form posts only to its own origin and the password field is not autofilled as a username", async ({ page }) => {
  await page.goto("/signup");
  await expect(page.locator("form")).toHaveAttribute("action", "/signup");
  await expect(page.getByLabel("Password")).toHaveAttribute("autocomplete", "new-password");
  await expect(page.getByLabel("Email address")).toHaveAttribute("autocomplete", "email");
});
