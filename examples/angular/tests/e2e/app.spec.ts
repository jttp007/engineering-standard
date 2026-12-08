import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page, type Route } from "@playwright/test";

const APOLLO = { id: "0f4a7d52-8c1e-4b6a-9e3d-2a5b7c9d1e01", name: "Apollo", budgetMinor: 1250000, createdAt: "2026-11-02T09:00:00.000Z" };
const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

type Handler = (route: Route) => Promise<void> | void;

// The API is not part of this example: each test answers /api requests itself.
async function api(page: Page, handlers: Record<string, Handler>) {
  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const key = `${request.method()} ${new URL(request.url()).pathname}`;
    const handler = handlers[key];
    if (handler === undefined) return route.fulfill({ status: 404, json: { title: "Not found" } });
    return handler(route);
  });
}

// Collects CSP and Trusted Types violations as the page reports them.
async function watchViolations(page: Page): Promise<() => Promise<string[]>> {
  await page.addInitScript(() => {
    const seen: string[] = [];
    (window as unknown as { __violations: string[] }).__violations = seen;
    document.addEventListener("securitypolicyviolation", (event) => seen.push(`${event.effectiveDirective} ${event.blockedURI}`));
  });
  return () => page.evaluate(() => (window as unknown as { __violations: string[] }).__violations);
}

async function expectNoAxeViolations(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(results.violations.map((violation) => violation.id)).toEqual([]);
}

test("the app runs under the CSP with Trusted Types enforced and reports no violations", async ({ page }) => {
  const violations = await watchViolations(page);
  await api(page, {
    "GET /api/projects": (route) => route.fulfill({ json: { projects: [APOLLO] } }),
    [`GET /api/projects/${APOLLO.id}`]: (route) => route.fulfill({ json: { ...APOLLO, notesHtml: "<p>Kick-off <strong>done</strong></p>" } }),
  });
  const response = await page.goto("/");
  expect(response!.headers()["content-security-policy"]).toContain("require-trusted-types-for 'script'");
  await expect(page).toHaveURL("/projects");
  await expect(page.getByRole("main").getByRole("listitem")).toHaveText("Apollo – $12,500.00");
  await page.getByRole("link", { name: "Apollo" }).click();
  await expect(page.locator(".notes strong")).toHaveText("done");
  await page.getByRole("navigation").getByRole("link", { name: "New project" }).click();
  await expect(page.getByLabel("Name")).toBeVisible();
  expect(await violations()).toEqual([]);
});

test("loading, error with retry, and success states", async ({ page }) => {
  let calls = 0;
  let release!: () => void;
  const held = new Promise<void>((resolve) => (release = resolve));
  await api(page, {
    "GET /api/projects": async (route) => {
      calls += 1;
      if (calls === 1) return route.fulfill({ status: 503, contentType: "text/plain", body: "busy" });
      await held;
      return route.fulfill({ json: { projects: [APOLLO] } });
    },
  });
  await page.goto("/projects");
  const alert = page.getByRole("main").getByRole("alert");
  await expect(alert).toContainText("The server answered 503.");
  await alert.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("main").getByRole("status")).toHaveText("Loading projects…");
  release();
  await expect(page.getByRole("link", { name: "Apollo" })).toBeVisible();
});

test("an empty list says so", async ({ page }) => {
  await api(page, { "GET /api/projects": (route) => route.fulfill({ json: { projects: [] } }) });
  await page.goto("/projects");
  await expect(page.getByText("No projects yet.")).toBeVisible();
});

test("leaving a page cancels its request", async ({ page }) => {
  await api(page, { "GET /api/projects": () => new Promise(() => {}) });
  const aborted = page.waitForEvent("requestfailed", (request) => request.url().endsWith("/api/projects"));
  await page.goto("/projects");
  await expect(page.getByRole("main").getByRole("status")).toHaveText("Loading projects…");
  await page.getByRole("navigation").getByRole("link", { name: "New project" }).click();
  expect((await aborted).failure()?.errorText).toBe("net::ERR_ABORTED");
});

test("a request that never answers ends at the deadline with a message", async ({ page }) => {
  await page.clock.install();
  await api(page, { "GET /api/projects": () => new Promise(() => {}) });
  await page.goto("/projects");
  await expect(page.getByRole("main").getByRole("status")).toHaveText("Loading projects…");
  await page.clock.runFor(10_100);
  await expect(page.getByRole("main").getByRole("alert")).toContainText("The server took too long to answer.");
});

test("creating a project with the keyboard sends the XSRF token, then focus and title follow", async ({ page, context }) => {
  await context.addCookies([{ name: "XSRF-TOKEN", value: "token-from-server", url: "http://localhost:4280" }]);
  let sent: unknown;
  let token: string | undefined;
  await api(page, {
    "POST /api/projects": async (route) => {
      sent = route.request().postDataJSON();
      token = await route.request().headerValue("x-xsrf-token") ?? undefined;
      await route.fulfill({ status: 201, json: { ...APOLLO, name: "Gemini", budgetMinor: 125050 } });
    },
    [`GET /api/projects/${APOLLO.id}`]: (route) => route.fulfill({ json: { ...APOLLO, name: "Gemini", budgetMinor: 125050 } }),
  });
  await page.goto("/projects/new");
  await page.getByLabel("Name").focus();
  await page.keyboard.type("Gemini");
  await page.keyboard.press("Tab");
  await page.keyboard.type("1250.5");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(`/projects/${APOLLO.id}`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Gemini");
  await expect(page).toHaveTitle("Project");
  await expect(page.getByRole("main")).toBeFocused();
  expect(sent).toEqual({ name: "Gemini", budget: "1250.50" });
  expect(token).toBe("token-from-server");
});

test("server validation errors are focused and linked like local ones", async ({ page }) => {
  await api(page, {
    "POST /api/projects": (route) =>
      route.fulfill({ status: 422, contentType: "application/problem+json", body: JSON.stringify({ title: "Invalid", errors: { name: "A project with this name exists." } }) }),
  });
  await page.goto("/projects/new");
  await page.getByLabel("Name").fill("Apollo");
  await page.getByLabel("Budget (USD)").fill("5");
  await page.getByRole("button", { name: "Create project" }).click();
  const summary = page.locator(".error-summary");
  await expect(summary).toBeFocused();
  await expect(summary.getByRole("link")).toHaveText("A project with this name exists.");
  await summary.getByRole("link").click();
  await expect(page.getByLabel("Name")).toBeFocused();
  await expect(page).toHaveURL("/projects/new");
  await expectNoAxeViolations(page);
});

const HOSTILE_NOTES =
  '<p>Kick-off <strong>done</strong><img src="https://tracker.example/pixel.gif" onerror="window.pwned=1"></p>' +
  '<a href="javascript:window.pwned=2">plan</a><script>window.pwned=3</script>' +
  '<span style="position:fixed;inset:0" onclick="window.pwned=4">cover</span>';

async function openHostileNotes(page: Page) {
  let trackerRequests = 0;
  await page.route("https://tracker.example/**", (route) => {
    trackerRequests += 1;
    return route.fulfill({ status: 204 });
  });
  await api(page, { [`GET /api/projects/${APOLLO.id}`]: (route) => route.fulfill({ json: { ...APOLLO, notesHtml: HOSTILE_NOTES } }) });
  await page.goto(`/projects/${APOLLO.id}`);
  const notes = page.locator(".notes");
  await expect(notes.locator("strong")).toHaveText("done");
  await expect(notes.locator("script")).toHaveCount(0);
  await expect(notes.locator("[onerror], [onclick], [style]")).toHaveCount(0);
  await expect(notes.getByText("plan")).toHaveAttribute("href", /^unsafe:javascript:/);
  await notes.getByText("plan").click();
  await notes.getByText("cover").click();
  expect(await page.evaluate(() => (window as unknown as { pwned?: number }).pwned)).toBeUndefined();
  // Angular's sanitizer keeps <img> with a remote src; only the CSP's img-src stops the request.
  await expect(notes.locator("img")).toHaveAttribute("src", "https://tracker.example/pixel.gif");
  return () => trackerRequests;
}

test("HTML notes pass through Angular's sanitizer, and the CSP stops what it keeps", async ({ page }) => {
  const violations = await watchViolations(page);
  const trackerRequests = await openHostileNotes(page);
  expect(trackerRequests()).toBe(0);
  // Chrome reports the event-handler attributes while Angular parses the markup in an inert
  // document, although they never run; the remote image is blocked by img-src.
  const reported = await violations();
  expect(reported).toContain("img-src https://tracker.example/pixel.gif");
  for (const violation of reported) expect(violation).toMatch(/^(script-src-attr inline|img-src https:\/\/tracker\.example\/pixel\.gif)$/);
});

test.describe("with the CSP switched off", () => {
  test.use({ bypassCSP: true });

  test("the sanitizer alone stops script, but the tracking image now loads", async ({ page }) => {
    const trackerRequests = await openHostileNotes(page);
    await expect.poll(trackerRequests).toBe(1);
  });
});

test("deep links work, and an unknown project or page says not found", async ({ page }) => {
  await api(page, {});
  await page.goto("/projects/7b2e9c14-3d6f-4a8b-b1c5-8e0f2a4d6c02");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Project not found");
  await page.goto("/no/such/page");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Page not found");
  await expect(page).toHaveTitle("Page not found");
});

test("pages pass axe WCAG 2.2 AA checks, and the skip link is the first stop on a deep link", async ({ page }) => {
  await api(page, {
    "GET /api/projects": (route) => route.fulfill({ json: { projects: [APOLLO] } }),
    [`GET /api/projects/${APOLLO.id}`]: (route) => route.fulfill({ json: { ...APOLLO, notesHtml: "<p>Notes</p>" } }),
  });
  for (const path of ["/projects", "/projects/new", `/projects/${APOLLO.id}`, "/no/such/page"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectNoAxeViolations(page);
  }
  await page.goto("/projects/new");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await expect(page).toHaveURL("/projects/new");
});
