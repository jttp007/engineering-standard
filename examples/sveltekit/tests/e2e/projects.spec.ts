import { expect, test } from "@playwright/test";
import { ALICE_PROJECT, BOB_PROJECT, PASSWORD, signedInAs } from "./support";

test("each user sees only their own projects", async ({ page }) => {
  await signedInAs(page, "alice");
  const list = page.getByRole("list", { name: "Projects" });
  await expect(list.getByRole("link", { name: "Apollo" })).toBeVisible();
  await expect(list).toContainText("$12,500.00");
  await expect(page.getByText("Borealis")).toHaveCount(0);
});

test("another user's project answers 404, exactly like a missing one", async ({ page }) => {
  await signedInAs(page, "alice");
  for (const id of [BOB_PROJECT, "00000000-0000-4000-8000-000000000000", "not-a-uuid"]) {
    const response = await page.goto(`/projects/${id}`);
    expect(response!.status(), id).toBe(404);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Page not found");
    await expect(page.getByText("Borealis")).toHaveCount(0);
  }
  expect((await page.goto(`/projects/${ALICE_PROJECT}`))!.status()).toBe(200);
});

test("with JavaScript, a failed submission keeps the page and focuses the error summary", async ({ page }) => {
  await signedInAs(page, "alice");
  await page.getByLabel("Project name").fill("   ");
  await page.getByLabel("Budget in US dollars").fill("12,50");
  await page.getByRole("button", { name: "Create project" }).click();
  const summary = page.locator(".error-summary");
  await expect(summary.getByRole("heading")).toHaveText("There are 2 problems");
  await expect(summary).toBeFocused();
  await expect(page.getByLabel("Budget in US dollars")).toHaveValue("12,50");
  await expect(page.getByLabel("Budget in US dollars")).toHaveAttribute("aria-invalid", "true");
  await expect(page.getByLabel("Budget in US dollars")).toHaveAccessibleDescription("Enter an amount such as 1250 or 1250.50.");
  await expect(page.getByLabel("Project name")).toHaveAccessibleDescription("Enter a project name.");

  // The summary links move focus to the field.
  await summary.getByRole("link", { name: "Enter a project name." }).click();
  await expect(page.getByLabel("Project name")).toBeFocused();
  await summary.getByRole("link", { name: "Enter an amount such as 1250 or 1250.50." }).click();
  await expect(page.getByLabel("Budget in US dollars")).toBeFocused();
});

test("with JavaScript, a valid project is created and the user lands on it", async ({ page }) => {
  await signedInAs(page, "alice");
  await page.getByLabel("Project name").fill("Gemini");
  await page.getByLabel("Budget in US dollars").fill("1250.5");
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page).toHaveURL(/\/projects\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Gemini");
  await expect(page.getByText("$1,250.50")).toBeVisible();
  // Going back runs the page's load again, so the new project is in the list.
  await page.goBack();
  await expect(page).toHaveURL("/projects");
  await expect(page.getByRole("list", { name: "Projects" }).getByRole("link", { name: "Gemini" }).first()).toBeVisible();
});

test.describe("without JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  test("sign-in and project creation still work as plain form posts", async ({ page }) => {
    await page.goto("/signin");
    await page.getByLabel("Username").fill("bob");
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL("/projects");

    await page.getByLabel("Project name").fill("Halley");
    await page.getByLabel("Budget in US dollars").fill("abc");
    await page.getByRole("button", { name: "Create project" }).click();
    await expect(page.locator(".error-summary h2")).toHaveText("There is a problem");
    await expect(page.getByLabel("Project name")).toHaveValue("Halley");

    await page.getByLabel("Budget in US dollars").fill("99");
    await page.getByRole("button", { name: "Create project" }).click();
    await expect(page).toHaveURL(/\/projects\/[0-9a-f-]{36}$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Halley");
  });
});

test("names are shown as text, never as markup", async ({ page }) => {
  await signedInAs(page, "alice");
  const name = `<img src=x onerror="window.xss=1">`;
  await page.getByLabel("Project name").fill(name);
  await page.getByLabel("Budget in US dollars").fill("1");
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
  expect(await page.evaluate(() => (window as unknown as { xss?: number }).xss)).toBeUndefined();
});

test("an enhanced failure answers with the status passed to fail()", async ({ page }) => {
  await signedInAs(page, "alice");
  const [response] = await Promise.all([
    page.waitForResponse((candidate) => candidate.request().method() === "POST"),
    page.getByRole("button", { name: "Create project" }).click(),
  ]);
  expect(response.status()).toBe(422);
});

test("text typed before the page's JavaScript has loaded survives hydration", async ({ page }) => {
  await signedInAs(page, "alice");
  // Hold back the scripts, type, then let them run.
  let release!: () => void;
  const held = new Promise<void>((resolve) => (release = resolve));
  await page.route("**/_app/immutable/**/*.js", async (route) => {
    await held;
    await route.continue();
  });
  await page.goto("/projects", { waitUntil: "commit" });
  await page.getByLabel("Project name").fill("Typed early");
  await page.getByLabel("Budget in US dollars").fill("12");
  release();
  await page.waitForFunction(() => document.querySelector("button[type=submit]:not([disabled])") !== null);
  await page.waitForLoadState("networkidle");
  await expect(page.getByLabel("Project name")).toHaveValue("Typed early");
  await expect(page.getByLabel("Budget in US dollars")).toHaveValue("12");
});
