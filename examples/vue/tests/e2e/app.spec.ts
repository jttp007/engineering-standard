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

function watchCsp(page: Page): string[] {
  const violations: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error" && /Content Security Policy/i.test(message.text())) violations.push(message.text());
  });
  return violations;
}

async function expectNoViolations(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(results.violations.map((violation) => violation.id)).toEqual([]);
}

test("the build runs under a strict CSP: no inline code, no eval, no violations", async ({ page }) => {
  const violations = watchCsp(page);
  await api(page, { "GET /api/projects": (route) => route.fulfill({ json: { projects: [APOLLO] } }) });
  const response = await page.goto("/");
  const csp = response!.headers()["content-security-policy"]!;
  expect(csp).toContain("script-src 'self';");
  expect(csp).toContain("style-src 'self';");
  expect(csp).not.toMatch(/unsafe-inline|unsafe-eval/);
  await expect(page.getByRole("link", { name: "Apollo" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Projects" })).toContainText("$12,500.00");
  expect(violations).toEqual([]);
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
  await page.goto("/");
  const alert = page.getByRole("main").getByRole("alert");
  await expect(alert).toContainText("The server answered 503.");
  await alert.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("main").getByRole("status")).toHaveText("Loading projects…");
  release();
  await expect(page.getByRole("link", { name: "Apollo" })).toBeVisible();
});

test("an empty list says so", async ({ page }) => {
  await api(page, { "GET /api/projects": (route) => route.fulfill({ json: { projects: [] } }) });
  await page.goto("/");
  await expect(page.getByText("You have no projects yet.")).toBeVisible();
});

test("leaving a page cancels its request", async ({ page }) => {
  await api(page, { "GET /api/projects": () => new Promise(() => {}) });
  const aborted = page.waitForEvent("requestfailed", (request) => request.url().endsWith("/api/projects"));
  await page.goto("/");
  await expect(page.getByRole("main").getByRole("status")).toHaveText("Loading projects…");
  await page.getByRole("navigation").getByRole("link", { name: "New project" }).click();
  expect((await aborted).failure()?.errorText).toBe("net::ERR_ABORTED");
});

test("creating a project with the keyboard, then focus and title follow the navigation", async ({ page }) => {
  let sent: unknown;
  await api(page, {
    "GET /api/projects": (route) => route.fulfill({ json: { projects: [] } }),
    "POST /api/projects": async (route) => {
      sent = route.request().postDataJSON();
      await route.fulfill({ status: 201, json: { ...APOLLO, name: "Gemini", budgetMinor: 125050 } });
    },
    [`GET /api/projects/${APOLLO.id}`]: (route) => route.fulfill({ json: { ...APOLLO, name: "Gemini", budgetMinor: 125050 } }),
  });
  await page.goto("/projects/new");
  await page.getByLabel("Project name").focus();
  await page.keyboard.type("Gemini");
  await page.keyboard.press("Tab");
  await page.keyboard.type("1250.5");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(`/projects/${APOLLO.id}`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Gemini");
  await expect(page).toHaveTitle("Project | Projects");
  await expect(page.getByRole("main")).toBeFocused();
  expect(sent).toEqual({ name: "Gemini", budget: "1250.50" });
});

test("server validation errors are focused and announced like local ones", async ({ page }) => {
  await api(page, {
    "POST /api/projects": (route) =>
      route.fulfill({ status: 422, contentType: "application/problem+json", body: JSON.stringify({ title: "Invalid", errors: { name: "A project with this name exists." } }) }),
  });
  await page.goto("/projects/new");
  await page.getByLabel("Project name").fill("Apollo");
  await page.getByLabel("Budget in US dollars").fill("5");
  await page.getByRole("button", { name: "Create project" }).click();
  const summary = page.locator(".error-summary");
  await expect(summary).toBeFocused();
  await expect(summary.getByRole("link")).toHaveText("A project with this name exists.");
  await summary.getByRole("link").click();
  await expect(page.getByLabel("Project name")).toBeFocused();
  await expectNoViolations(page);
});

const HOSTILE_NOTES = '<p>Kick-off <strong>done</strong><img src=x onerror="window.pwned=1"></p><a href="javascript:window.pwned=2">plan</a>';

async function openHostileNotes(page: Page) {
  await api(page, { [`GET /api/projects/${APOLLO.id}`]: (route) => route.fulfill({ json: { ...APOLLO, notesHtml: HOSTILE_NOTES } }) });
  await page.goto(`/projects/${APOLLO.id}`);
  const notes = page.locator(".rich-text");
  await expect(notes.locator("strong")).toHaveText("done");
  await expect(notes.locator("img")).toHaveCount(0);
  await expect(notes.getByText("plan")).not.toHaveAttribute("href", /.*/);
  await page.getByText("plan").click();
  expect(await page.evaluate(() => (window as unknown as { pwned?: number }).pwned)).toBeUndefined();
}

test("HTML notes from the API are sanitized before rendering", async ({ page }) => {
  const violations = watchCsp(page);
  await openHostileNotes(page);
  // Chrome reports the onerror attribute while DOMPurify parses the markup in an inert document,
  // although the handler never runs (the next test shows that). Expect such reports in CSP
  // monitoring; they are not a sign that the sanitizer failed.
  for (const violation of violations) expect(violation).toMatch(/^Executing inline event handler violates/);
});

test.describe("with the CSP switched off", () => {
  test.use({ bypassCSP: true });

  test("the sanitizer alone stops the injected handlers", async ({ page }) => {
    await openHostileNotes(page);
  });
});

test("deep links work, and an unknown project or page says not found", async ({ page }) => {
  await api(page, {});
  await page.goto("/projects/7b2e9c14-3d6f-4a8b-b1c5-8e0f2a4d6c02");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Project not found");
  await page.goto("/no/such/page");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Page not found");
  await expect(page).toHaveTitle("Page not found | Projects");
});

test("pages pass axe WCAG 2.2 AA checks, and the skip link is the first stop", async ({ page }) => {
  await api(page, {
    "GET /api/projects": (route) => route.fulfill({ json: { projects: [APOLLO] } }),
    [`GET /api/projects/${APOLLO.id}`]: (route) => route.fulfill({ json: { ...APOLLO, notesHtml: "<p>Notes</p>" } }),
  });
  for (const path of ["/", "/projects/new", `/projects/${APOLLO.id}`, "/no/such/page"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expectNoViolations(page);
  }
  // A deep link is a first load too: focus stays at the top, so the skip link is the first stop.
  await page.goto("/projects/new");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
});
