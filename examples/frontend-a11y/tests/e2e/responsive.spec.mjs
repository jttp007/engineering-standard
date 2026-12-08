import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const PAGES = ["/signup", "/signup?name=&email=x", "/list", "/list?state=empty", "/list?state=error"];

async function axeIds(page) {
  const results = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  return results.violations.map((violation) => violation.id);
}

const style = (page, selector, property) =>
  page.locator(selector).first().evaluate((element, name) => getComputedStyle(element).getPropertyValue(name), property);

test("the viewport allows zoom and the page declares both colour schemes", async ({ page }) => {
  await page.goto("/signup");
  const viewport = await page.locator('meta[name="viewport"]').getAttribute("content");
  expect(viewport).toBe("width=device-width, initial-scale=1");
  expect(viewport).not.toMatch(/user-scalable|maximum-scale/);
  expect(await style(page, "html", "color-scheme")).toBe("light dark");
});

test.describe("dark colour scheme", () => {
  test.use({ colorScheme: "dark" });

  test("switches to the dark tokens and passes axe, including contrast, on every page and state", async ({ page }) => {
    for (const path of PAGES) {
      await page.goto(path);
      expect(await style(page, "body", "background-color"), path).toBe("rgb(18, 18, 18)");
      expect(await axeIds(page), path).toEqual([]);
    }
  });
});

test("the light scheme keeps the light tokens", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/signup");
  expect(await style(page, "body", "background-color")).toBe("rgb(255, 255, 255)");
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("removes transitions", async ({ page }) => {
    await page.goto("/signup");
    expect(await style(page, "button", "transition-duration")).toBe("0s");
  });
});

test("without a motion preference the button transition stays", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/signup");
  expect(await style(page, "button", "transition-duration")).toBe("0.15s");
});

test("more contrast thickens field borders and darkens hints", async ({ page }) => {
  await page.emulateMedia({ contrast: "more" });
  await page.goto("/signup");
  expect(await style(page, "input", "border-top-width")).toBe("3px");
  expect(await style(page, ".hint", "color")).toBe(await style(page, "body", "color"));
});

test.describe("forced colours", () => {
  test.use({ forcedColors: "active" });

  test("controls keep visible borders and focus uses a system colour", async ({ page }) => {
    await page.goto("/signup");
    expect(await style(page, "input", "border-top-style")).toBe("solid");
    expect(await style(page, "button", "border-top-style")).toBe("solid");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    const focused = await page.evaluate(() => {
      const element = document.activeElement;
      const computed = getComputedStyle(element);
      return { style: computed.outlineStyle, width: parseFloat(computed.outlineWidth) };
    });
    expect(focused.style).toBe("solid");
    expect(focused.width).toBeGreaterThanOrEqual(3);
    // The browser's system colours apply because the page does not opt out of forced colours.
    const colours = await page.evaluate(() => {
      const probe = (value) => {
        const element = document.createElement("span");
        element.style.color = value;
        document.body.append(element);
        const colour = getComputedStyle(element).color;
        element.remove();
        return colour;
      };
      const button = document.querySelector("button");
      button.disabled = true;
      const result = { outline: getComputedStyle(document.activeElement).outlineColor, disabled: getComputedStyle(button).color, highlight: probe("Highlight"), grayText: probe("GrayText") };
      button.disabled = false;
      return result;
    });
    expect(colours.outline).toBe(colours.highlight);
    expect(colours.disabled).toBe(colours.grayText);
    expect(await axeIds(page)).toEqual([]);
  });
});

test("print hides navigation and controls and shows link targets", async ({ page }) => {
  await page.goto("/list?state=empty");
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("navigation")).toBeHidden();
  await expect(page.locator(".skip-link")).toBeHidden();
  const after = await page.locator("main a.button").evaluate((element) => getComputedStyle(element, "::after").content);
  expect(after).toBe('" (/signup)"');
  await page.emulateMedia({ media: "screen" });
  await expect(page.getByRole("navigation")).toBeVisible();
});

test.describe("narrow touch screen", () => {
  test.use({ viewport: { width: 320, height: 640 }, hasTouch: true, isMobile: true });

  test.describe("with a wide table", () => {
    // A test stylesheet widens the cells; the CSP would block it, so it is bypassed for this test only.
    test.use({ bypassCSP: true });

    test("the table scrolls inside a labelled, focusable region instead of the page", async ({ page }) => {
      await page.goto("/list");
      await page.addStyleTag({ content: "td, th { white-space: nowrap; min-width: 14rem; }" });
      const region = page.getByRole("region", { name: "Your projects" });
      await expect(region).toHaveAttribute("tabindex", "0");
      const sizes = await region.evaluate((element) => ({ scroll: element.scrollWidth, client: element.clientWidth }));
      expect(sizes.scroll).toBeGreaterThan(sizes.client);
      const pageOverflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(pageOverflow).toBeLessThanOrEqual(0);
      await region.focus();
      await page.keyboard.press("ArrowRight");
      await expect.poll(() => region.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);
    });
  });

  test("controls are at least 24 by 24 px and the primary button at least 44 px high", async ({ page }) => {
    await page.goto("/signup");
    const button = await page.getByRole("button", { name: "Create account" }).boundingBox();
    expect(button.height).toBeGreaterThanOrEqual(44);
    for (const input of await page.locator("input").all()) {
      const box = await input.boundingBox();
      expect(box.height).toBeGreaterThanOrEqual(24);
      expect(box.width).toBeGreaterThanOrEqual(24);
    }
    await page.getByLabel("Full name").tap();
    await expect(page.getByLabel("Full name")).toBeFocused();
  });
});

test("right-to-left text mirrors the layout through logical properties", async ({ page }) => {
  await page.goto("/list");
  await page.evaluate(() => document.documentElement.setAttribute("dir", "rtl"));
  expect(await style(page, "caption", "text-align")).toBe("start");
  const caption = await page.locator("caption").boundingBox();
  const table = await page.locator("table").boundingBox();
  // In right-to-left text, "start" is the right edge.
  expect(Math.round(caption.x + caption.width)).toBeGreaterThanOrEqual(Math.round(table.x + table.width) - 1);
  await page.keyboard.press("Tab");
  const skip = await page.locator(".skip-link").boundingBox();
  const width = page.viewportSize().width;
  expect(skip.x + skip.width).toBeGreaterThan(width - 40);
});
