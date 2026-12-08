import { expect, test } from "@playwright/test";
import { nonceFrom, signedInAs } from "./support";

test.describe("response headers", () => {
  test("pages carry a nonce CSP and the fixed security headers, and no framework banner", async ({ request }) => {
    const response = await request.get("/");
    expect(response.status()).toBe(200);
    const headers = response.headers();
    const csp = headers["content-security-policy"]!;
    expect(csp).toContain("default-src 'self'");
    expect(csp).toMatch(/script-src 'self' 'nonce-[^']+' 'strict-dynamic'/);
    expect(csp).toContain("object-src 'none'");
    expect(csp).toContain("base-uri 'self'");
    expect(csp).toContain("form-action 'self'");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).not.toContain("unsafe-inline");
    expect(csp).not.toContain("unsafe-eval");
    expect(headers["x-content-type-options"]).toBe("nosniff");
    expect(headers["referrer-policy"]).toBe("strict-origin-when-cross-origin");
    expect(headers["permissions-policy"]).toContain("camera=()");
    expect(headers["cross-origin-opener-policy"]).toBe("same-origin");
    expect(headers["strict-transport-security"]).toBe("max-age=63072000; includeSubDomains");
    expect(headers["x-powered-by"]).toBeUndefined();
    // Pages read the session, so they must never be stored by a shared cache.
    expect(headers["cache-control"]).toContain("private");
    expect(headers["cache-control"]).toContain("no-store");
  });

  test("every rendered script carries this response's nonce, and the nonce changes per response", async ({ request }) => {
    const first = await request.get("/signin");
    const second = await request.get("/signin");
    const nonce = nonceFrom(first.headers()["content-security-policy"]!);
    expect(nonceFrom(second.headers()["content-security-policy"]!)).not.toBe(nonce);
    const html = await first.text();
    const scripts = html.match(/<script\b[^>]*>/g) ?? [];
    expect(scripts.length).toBeGreaterThan(0);
    for (const tag of scripts) expect(tag).toContain(`nonce="${nonce}"`);
  });

  test("the API and error responses get the headers too", async ({ request }) => {
    for (const path of ["/api/projects", "/no-such-page"]) {
      const headers = (await request.get(path)).headers();
      expect(headers["content-security-policy"], path).toContain("frame-ancestors 'none'");
      expect(headers["x-content-type-options"], path).toBe("nosniff");
      expect(headers["x-powered-by"], path).toBeUndefined();
    }
  });

  test("build assets are immutable and cacheable by anyone", async ({ page, request }) => {
    await page.goto("/");
    const src = await page.locator("script[src^='/_next/static/']").first().getAttribute("src");
    const headers = (await request.get(src!)).headers();
    expect(headers["cache-control"]).toBe("public, max-age=31536000, immutable");
  });

  test("the browser runs the framework's scripts but blocks injected inline handlers", async ({ page }) => {
    const violations: string[] = [];
    page.on("console", (message) => {
      if (message.type() === "error" && /Content Security Policy/i.test(message.text())) violations.push(message.text());
    });
    await signedInAs(page, "alice");
    // The sign-in form is a client component, so reaching /projects through it means hydration worked.
    expect(violations).toEqual([]);

    // The usual shape of an HTML injection: markup with an event handler attribute.
    await page.evaluate(() => {
      document.body.insertAdjacentHTML("beforeend", '<img src="/missing.png" onerror="window.injected = true">');
    });
    await expect.poll(() => violations.length).toBeGreaterThan(0);
    expect(await page.evaluate(() => (window as unknown as { injected?: boolean }).injected)).toBeUndefined();
  });

  test("health is public, small and never cached", async ({ request }) => {
    const response = await request.get("/api/health");
    expect(response.status()).toBe(200);
    expect(await response.json()).toEqual({ status: "ok" });
    expect(response.headers()["cache-control"]).toBe("no-store");
  });
});

test.describe("authorization does not depend on the proxy", () => {
  test("without a session cookie, /projects redirects to sign-in with the path to return to", async ({ request }) => {
    const response = await request.get("/projects?tab=all", { maxRedirects: 0 });
    expect(response.status()).toBe(303);
    expect(response.headers()["location"]).toBe("/signin?next=%2Fprojects%3Ftab%3Dall");
  });

  test("a forged session cookie gets past the proxy's quick check but not past the data layer", async ({ request }) => {
    const forged = { Cookie: `__Host-session=${"A".repeat(43)}` };
    const page = await request.get("/projects", { headers: forged, maxRedirects: 0 });
    expect(page.status()).toBe(307);
    expect(page.headers()["location"]).toBe("/signin?next=/projects");
    const api = await request.get("/api/projects", { headers: forged });
    expect(api.status()).toBe(401);
  });

  test("the header that skipped middleware in CVE-2025-29927 changes nothing", async ({ request }) => {
    const headers = { "x-middleware-subrequest": "proxy:proxy:proxy:proxy:proxy", Cookie: `__Host-session=${"B".repeat(43)}` };
    const page = await request.get("/projects", { headers, maxRedirects: 0 });
    expect(page.status()).toBe(307);
    expect(await page.text()).not.toContain("Apollo");
    expect((await request.get("/api/projects", { headers })).status()).toBe(401);
  });
});
