import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { ALICE_PROJECT, signedInAs } from "./support";

const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function expectNoViolations(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(results.violations.map((violation) => `${violation.id}: ${violation.nodes.map((node) => node.target).join(", ")}`)).toEqual([]);
}

test("public pages pass axe WCAG 2.2 AA checks", async ({ page }) => {
  for (const path of ["/", "/signin", "/no-such-page"]) {
    await page.goto(path);
    await expectNoViolations(page);
  }
});

test("signed-in pages, including the error state, pass axe checks", async ({ page }) => {
  await signedInAs(page, "alice");
  await expectNoViolations(page);
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.locator(".error-summary")).toBeFocused();
  await expectNoViolations(page);
  await page.goto(`/projects/${ALICE_PROJECT}`);
  await expectNoViolations(page);
});

test("each page has a language, a title and one main landmark with one h1", async ({ page }) => {
  await signedInAs(page, "alice");
  for (const [path, title] of [["/", "Projects"], ["/projects", "Your projects | Projects"], [`/projects/${ALICE_PROJECT}`, "Project | Projects"]] as const) {
    await page.goto(path);
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page).toHaveTitle(title);
    await expect(page.getByRole("main")).toHaveCount(1);
    await expect(page.getByRole("main").getByRole("heading", { level: 1 })).toHaveCount(1);
  }
});

test("the first Tab reaches the skip link, which moves focus to the main content", async ({ page }) => {
  await page.goto("/signin");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to main content" });
  await expect(skip).toBeFocused();
  await expect(skip).toBeInViewport();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Username")).toBeFocused();
});

test("the sign-in form can be completed with the keyboard alone", async ({ page }) => {
  await page.goto("/signin");
  await page.getByLabel("Username").focus();
  await page.keyboard.type("alice");
  await page.keyboard.press("Tab");
  await page.keyboard.type("correct horse battery staple");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL("/projects");
});

test("the route announcer is visually hidden and reads the new page title after a client-side navigation", async ({ page }) => {
  await signedInAs(page, "alice");
  await page.getByRole("link", { name: "Apollo" }).click();
  await expect(page).toHaveURL(/\/projects\/[0-9a-f-]{36}$/);
  const announcer = page.locator("#svelte-announcer");
  await expect(announcer).toHaveText("Project | Projects");
  const box = await announcer.boundingBox();
  expect(box!.width).toBeLessThanOrEqual(1);
  expect(box!.height).toBeLessThanOrEqual(1);
});
