import { expect, test } from "@playwright/test";
import { ORIGIN } from "../../playwright.config";
import { ALICE_PROJECT, BOB_PROJECT, nonceFrom, signedInAs } from "./support";

test.describe("response headers", () => {
  test("pages carry SvelteKit's nonce CSP and the security headers from the handle hook", async ({ request }) => {
    const response = await request.get("/");
    expect(response.status()).toBe(200);
    const headers = response.headers();
    const csp = headers["content-security-policy"]!;
    expect(csp).toMatch(/script-src 'self' 'nonce-[^']+'/);
    for (const directive of ["default-src 'self'", "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'"]) {
      expect(csp).toContain(directive);
    }
    expect(csp).not.toContain("unsafe-inline");
    expect(headers["x-content-type-options"]).toBe("nosniff");
    expect(headers["referrer-policy"]).toBe("strict-origin-when-cross-origin");
    expect(headers["permissions-policy"]).toContain("camera=()");
    expect(headers["cross-origin-opener-policy"]).toBe("same-origin");
    expect(headers["strict-transport-security"]).toBe("max-age=63072000; includeSubDomains");
    expect(headers["x-powered-by"]).toBeUndefined();
    expect(headers["cache-control"]).toBe("private, no-store");
  });

  test("every rendered script carries this response's nonce, and the nonce changes per response", async ({ request }) => {
    const first = await request.get("/signin");
    const second = await request.get("/signin");
    const nonce = nonceFrom(first.headers()["content-security-policy"]!);
    expect(nonceFrom(second.headers()["content-security-policy"]!)).not.toBe(nonce);
    const scripts = (await first.text()).match(/<script\b[^>]*>/g) ?? [];
    expect(scripts.length).toBeGreaterThan(0);
    for (const tag of scripts) expect(tag).toContain(`nonce="${nonce}"`);
  });

  test("endpoints and error pages get the headers too", async ({ request }) => {
    for (const path of ["/api/projects", "/no-such-page"]) {
      const headers = (await request.get(path)).headers();
      expect(headers["x-content-type-options"], path).toBe("nosniff");
      expect(headers["strict-transport-security"], path).toBeDefined();
    }
    expect((await request.get("/no-such-page")).headers()["content-security-policy"]).toContain("frame-ancestors 'none'");
  });

  test("build assets are immutable and cacheable by anyone", async ({ page, request }) => {
    await page.goto("/");
    const href = await page.locator("link[rel='modulepreload']").first().getAttribute("href");
    const headers = (await request.get(new URL(href!, `${ORIGIN}/`).pathname)).headers();
    expect(headers["cache-control"]).toBe("public,max-age=31536000,immutable");
  });

  test("the browser runs SvelteKit's scripts but blocks injected inline handlers", async ({ page }) => {
    const violations: string[] = [];
    page.on("console", (message) => {
      if (message.type() === "error" && /Content Security Policy/i.test(message.text())) violations.push(message.text());
    });
    await signedInAs(page, "alice");
    expect(violations).toEqual([]);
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

test.describe("authorization", () => {
  test("without a session, /projects redirects to sign-in with the path to return to", async ({ request }) => {
    const response = await request.get("/projects", { maxRedirects: 0 });
    expect(response.status()).toBe(303);
    expect(response.headers()["location"]).toBe("/signin?next=%2Fprojects");
  });

  test("a forged session cookie gets a redirect from pages and 401 from the API", async ({ request }) => {
    const forged = { Cookie: `__Host-session=${"A".repeat(43)}` };
    const page = await request.get("/projects", { headers: forged, maxRedirects: 0 });
    expect(page.status()).toBe(303);
    expect((await request.get("/api/projects", { headers: forged })).status()).toBe(401);
  });

  test("the data endpoint used for client-side navigation applies the same checks", async ({ page, request }) => {
    // Without a session: a redirect instruction, no project data.
    const anonymous = await request.get("/projects/__data.json");
    const body = await anonymous.text();
    expect(body).toContain('"type":"redirect"');
    expect(body).not.toContain("Apollo");
    // Signed in as Alice: her projects' display fields only, and a 404 for Bob's project.
    await signedInAs(page, "alice");
    const list = await (await page.request.get("/projects/__data.json")).text();
    expect(list).toContain("Apollo");
    expect(list).not.toContain("ownerId");
    expect(list).not.toContain("budgetMinor");
    expect(await (await page.request.get(`/projects/${ALICE_PROJECT}/__data.json`)).text()).toContain("Apollo");
    const other = await (await page.request.get(`/projects/${BOB_PROJECT}/__data.json`)).text();
    expect(other).toContain('"status":404');
    expect(other).not.toContain("Borealis");
  });

  test("SvelteKit refuses cross-origin form posts to actions and endpoints before the code runs", async ({ request }) => {
    const form = await request.post("/signin", {
      headers: { Origin: "https://evil.example", "Content-Type": "application/x-www-form-urlencoded" },
      data: Buffer.from("username=alice&password=x"),
      maxRedirects: 0,
    });
    expect(form.status()).toBe(403);
    expect(await form.text()).toBe("Cross-site POST form submissions are forbidden");
    const plain = await request.post("/api/projects", { headers: { Origin: "https://evil.example", "Content-Type": "text/plain" }, data: Buffer.from("{}") });
    expect(plain.status()).toBe(403);
  });
});

test("an unexpected error shows a reference and no detail", async ({ request }) => {
  // A multipart body that cannot be parsed makes request.formData() throw inside the action.
  const response = await request.post("/signin", {
    headers: { Origin: ORIGIN, "Content-Type": "multipart/form-data; boundary=x", Accept: "text/html" },
    data: Buffer.from("this is not multipart"),
    maxRedirects: 0,
  });
  expect(response.status()).toBe(500);
  const html = await response.text();
  expect(html).toContain("Something went wrong");
  expect(html).toMatch(/Reference: [0-9a-f-]{36}/);
  expect(html).not.toMatch(/TypeError|multipart|formData/i);
});
