import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const PAGES = [
  "/signup",
  "/list",
  "/list?state=loading",
  "/list?state=empty",
  "/list?state=error",
  "/welcome?name=Ada&next=/list",
];

async function scan(page) {
  return new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
}

for (const path of PAGES) {
  test(`axe finds no WCAG 2.2 A/AA violations on ${path}`, async ({ page }) => {
    await page.goto(path);
    const { violations } = await scan(page);
    expect(violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
  });
}

test("axe finds no violations on the error state of the form", async ({ page }) => {
  await page.goto("/signup");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.locator("#error-summary")).toBeFocused();
  const { violations } = await scan(page);
  expect(violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
});

test("the automated check can fail: the deliberately bad fixture is flagged", async ({ page }) => {
  await page.goto("/fixtures/bad-signup");
  const { violations } = await scan(page);
  const ids = violations.map((v) => v.id);
  for (const expected of ["image-alt", "color-contrast", "html-has-lang", "document-title"]) {
    expect(ids).toContain(expected);
  }
});

test("automated checks miss real defects, so manual review stays required", async ({ page }) => {
  // The same fixture has a placeholder-only input and a <div> acting as a button.
  // axe accepts a placeholder as an accessible name and cannot know the div is meant to be a control,
  // so neither is reported. Keyboard and screen reader review must catch them.
  await page.goto("/fixtures/bad-signup");
  const { violations } = await scan(page);
  const ids = violations.map((v) => v.id);
  expect(ids).not.toContain("label");
  expect(ids).not.toContain("button-name");
  await page.keyboard.press("Tab");
  expect(await page.evaluate(() => document.activeElement.tagName)).toBe("INPUT");
  await page.keyboard.press("Tab");
  expect(await page.evaluate(() => document.activeElement === document.body)).toBe(true); // div button unreachable
});

test("pages have one h1, a main landmark, and a title that identifies the page", async ({ page }) => {
  for (const path of PAGES) {
    await page.goto(path);
    await expect(page.locator("h1")).toHaveCount(1);
    await expect(page.getByRole("main")).toHaveCount(1);
    expect((await page.title()).length).toBeGreaterThan(5);
  }
});

test("the skip link is the first tab stop and moves focus to main", async ({ page }) => {
  await page.goto("/signup");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main")).toBeFocused();
});

test("every interactive control has a visible focus indicator and a 24px target", async ({ page }) => {
  await page.goto("/signup");
  const controls = page.locator("a, button, input");
  const count = await controls.count();
  expect(count).toBeGreaterThan(5);
  for (let i = 0; i < count; i++) {
    await page.keyboard.press("Tab");
    const info = await page.evaluate(() => {
      const el = document.activeElement;
      const box = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      return {
        tag: el.tagName,
        outline: style.outlineStyle,
        width: style.outlineWidth,
        w: box.width,
        h: box.height,
      };
    });
    expect(info.outline, `${info.tag} focus outline`).not.toBe("none");
    expect(parseFloat(info.width), `${info.tag} outline width`).toBeGreaterThanOrEqual(2);
    if (info.tag !== "A") {
      // WCAG 2.2 SC 2.5.8 target size (minimum): 24 by 24 CSS pixels for non-inline targets.
      expect(info.w, `${info.tag} width`).toBeGreaterThanOrEqual(24);
      expect(info.h, `${info.tag} height`).toBeGreaterThanOrEqual(24);
    }
  }
});

for (const [width, label] of [[320, "320px (400% zoom equivalent)"], [768, "768px"], [1280, "1280px"]]) {
  test(`no horizontal scrolling at ${label}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    for (const path of ["/signup", "/list"]) {
      await page.goto(path);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, path).toBeLessThanOrEqual(0);
    }
  });
}

test.describe("text spacing override", () => {
  // Injecting a user stylesheet is a test technique; the page's own CSP stays strict elsewhere.
  test.use({ bypassCSP: true });
  test("text can be resized to 200% and spacing overridden without clipping the form", async ({ page }) => {
  await page.goto("/signup");
  await page.addStyleTag({
    content: "html{font-size:200%} *{line-height:1.5 !important;letter-spacing:0.12em !important;word-spacing:0.16em !important}",
  });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  const button = page.getByRole("button", { name: "Create account" });
  await button.scrollIntoViewIfNeeded();
  await expect(button).toBeInViewport({ ratio: 1 }); // reachable and not clipped at the right edge
});
});
