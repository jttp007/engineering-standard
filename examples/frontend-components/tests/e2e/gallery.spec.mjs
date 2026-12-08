import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// The gallery renders every component; these tests run it in Chromium against the production build.
const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function axe(page) {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  return violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

// The build minifies colours (#ffffff becomes #fff), so a token is compared by the colour it
// computes to, not by its text.
const tokenColor = (page, name) =>
  page.evaluate((n) => {
    const probe = document.createElement("span");
    probe.style.color = `var(${n})`;
    document.body.append(probe);
    const value = getComputedStyle(probe).color;
    probe.remove();
    return value;
  }, name);

for (const theme of ["light", "dark", "contrast"]) {
  test(`${theme} theme: no axe violations, with the error field, a selected tab and the open dialog`, async ({ page }) => {
    await page.goto(`/?theme=${theme}`);
    await expect(page.getByRole("heading", { name: "Atlas", level: 3 }).first()).toBeVisible();
    expect(await axe(page)).toEqual([]);
    await page.getByRole("tab", { name: "Members" }).click();
    expect(await axe(page)).toEqual([]);
    await page.getByRole("button", { name: "Delete project" }).click();
    await expect(page.getByRole("dialog", { name: "Delete Atlas?" })).toBeVisible();
    expect(await axe(page)).toEqual([]);
  });

  test(`${theme} theme: components draw with the theme's tokens`, async ({ page }) => {
    await page.goto(`/?theme=${theme}`);
    const primary = page.getByRole("button", { name: "Save" });
    expect(await primary.evaluate((el) => getComputedStyle(el).backgroundColor)).toBe(await tokenColor(page, "--color-action"));
    expect(await page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor)).toBe(
      await tokenColor(page, "--color-surface"),
    );
  });
}

test("without data-theme, the user's preferences choose the theme, and more contrast wins over dark", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light", contrast: "no-preference" });
  await page.goto("/");
  expect(await tokenColor(page, "--color-surface")).toBe("rgb(255, 255, 255)");
  await page.emulateMedia({ colorScheme: "dark" });
  expect(await tokenColor(page, "--color-surface")).toBe("rgb(22, 25, 29)");
  expect(await axe(page)).toEqual([]);
  await page.emulateMedia({ colorScheme: "dark", contrast: "more" });
  expect(await tokenColor(page, "--color-text")).toBe("rgb(0, 0, 0)");
  // An explicit choice beats the preference.
  await page.goto("/?theme=dark");
  expect(await tokenColor(page, "--color-text")).toBe("rgb(246, 247, 249)");
});

test("tabs: one tab stop, arrow keys move and select, disabled tabs are skipped", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("textbox", { name: "Budget" }).focus();
  await page.keyboard.press("Tab");
  const overview = page.getByRole("tab", { name: "Overview" });
  await expect(overview).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Members" })).toBeFocused();
  await expect(page.getByRole("tabpanel")).toHaveText("Members content.");
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Settings" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("tabpanel", { name: "Settings" })).toBeFocused();
});

test("dialog: focus moves in, the page behind is inert, Escape closes and focus returns", async ({ page }) => {
  await page.goto("/");
  const opener = page.getByRole("button", { name: "Delete project" });
  await opener.click();
  const dialog = page.getByRole("dialog", { name: "Delete Atlas?" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();
  // Content outside a modal dialog is inert: it cannot take focus.
  const outsideFocusable = await page.getByRole("button", { name: "Save" }).evaluate((el) => {
    el.focus();
    return document.activeElement === el;
  });
  expect(outsideFocusable).toBe(false);
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(opener).toBeFocused();
});

test("dialog: each action closes it, reports the result and returns focus", async ({ page }) => {
  await page.goto("/");
  const opener = page.getByRole("button", { name: "Delete project" });
  await opener.click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(page.getByText("Deleted.")).toBeVisible();
  await expect(opener).toBeFocused();
  await opener.click();
  await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByText("Kept.")).toBeVisible();
  // The dialog can open again after closing, so React's state followed the native close.
  await opener.click();
  await expect(page.getByRole("dialog")).toBeVisible();
});

test("external links: the hidden new-tab text is part of the name, and a javascript: URL is not a link", async ({ page }) => {
  await page.goto("/");
  const handbook = page.getByRole("link", { name: "Handbook (opens in a new tab)", exact: true });
  await expect(handbook).toHaveAttribute("rel", "noopener noreferrer");
  await expect(page.locator('a[href^="javascript"]')).toHaveCount(0);
  await expect(page.getByRole("article", { name: "Beacon" }).getByText("Documentation")).toBeVisible();
  await expect(page.getByRole("article", { name: "Beacon" }).getByRole("link")).toHaveCount(0);
});

test("forced colours: buttons keep a visible border and focus keeps a visible outline", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await page.goto("/");
  const save = page.getByRole("button", { name: "Save" });
  const border = await save.evaluate((el) => getComputedStyle(el).borderTopColor);
  const background = await save.evaluate((el) => getComputedStyle(el).backgroundColor);
  expect(border).not.toBe("rgba(0, 0, 0, 0)");
  expect(border).not.toBe(background);
  await save.focus();
  await page.keyboard.press("Shift+Tab");
  await page.keyboard.press("Tab");
  expect(await save.evaluate((el) => getComputedStyle(el).outlineStyle)).toBe("solid");
});

test("touch targets: buttons, tabs and inputs are at least 44 by 44 CSS pixels", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.goto("/");
  const targets = page.locator(".button, .tabs__tab, .field__input");
  const count = await targets.count();
  expect(count).toBeGreaterThan(8);
  for (let i = 0; i < count; i += 1) {
    const box = await targets.nth(i).boundingBox();
    if (box === null) continue; // the closed dialog's buttons
    expect(box.height, await targets.nth(i).textContent()).toBeGreaterThanOrEqual(44);
    expect(box.width, await targets.nth(i).textContent()).toBeGreaterThanOrEqual(44);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});
