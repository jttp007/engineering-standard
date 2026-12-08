import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

// The web-vitals library, loaded into each page before its own scripts, records every report.
// The IIFE build is not in the package's exports, so it is read from its path.
const WEB_VITALS = readFileSync(new URL("../node_modules/web-vitals/dist/web-vitals.iife.js", import.meta.url), "utf8");

test.beforeEach(async ({ page }) => {
  // Init scripts do not run at the top level, so the library's global is attached by hand.
  await page.addInitScript(`${WEB_VITALS}\nwindow.webVitals = webVitals;`);
  await page.addInitScript(() => {
    window.__vitals = {};
    const record = (metric) => {
      window.__vitals[metric.name] = { value: metric.value, element: metric.entries.at(-1)?.element?.className ?? metric.entries.at(-1)?.target?.id };
    };
    const start = () => {
      for (const name of ["onLCP", "onCLS", "onINP", "onFCP", "onTTFB"]) window.webVitals[name](record, { reportAllChanges: true });
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
    else start();
  });
});

const vitals = (page) => page.evaluate(() => window.__vitals);

test("a sized hero image gives no layout shift and an LCP within 2.5 s on a 4x slower CPU", async ({ page }) => {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  await page.goto("/good");
  await page.locator("img.hero").evaluate((img) => img.decode());
  await page.waitForTimeout(500);
  const { LCP, CLS } = await vitals(page);
  expect(LCP.element).toBe("hero");
  expect(LCP.value).toBeLessThan(2500);
  expect(CLS?.value ?? 0).toBeLessThan(0.01);
});

test("an image without dimensions that arrives late pushes the text down: CLS above 0.1", async ({ page }) => {
  await page.goto("/unsized");
  await page.locator("img.hero").evaluate((img) => img.decode());
  await page.waitForTimeout(300);
  const { CLS } = await vitals(page);
  expect(CLS.value).toBeGreaterThan(0.1);
});

test("the same late image with width and height shifts nothing", async ({ page }) => {
  await page.route("**/unsized", async (route) => {
    const response = await route.fetch();
    const body = (await response.text()).replace('alt="Chart', 'width="1200" height="600" alt="Chart');
    await route.fulfill({ response, body });
  });
  await page.goto("/unsized");
  await page.locator("img.hero").evaluate((img) => img.decode());
  await page.waitForTimeout(300);
  const { CLS } = await vitals(page);
  expect(CLS?.value ?? 0).toBeLessThan(0.01);
});

test("a click handler that blocks for 300 ms gives an INP above 200 ms", async ({ page }) => {
  await page.goto("/blocking");
  await page.getByRole("button", { name: "Filter projects" }).click();
  await expect(page.getByRole("status")).toHaveText("Filtered.");
  // Event timing entries arrive after the next frame, so wait for the report.
  await expect.poll(async () => (await vitals(page)).INP?.value ?? 0).toBeGreaterThan(200);
});

test("the same work split up after showing feedback keeps INP within 200 ms", async ({ page }) => {
  await page.goto("/yielding");
  await page.evaluate(() => {
    window.__statusTexts = [];
    const status = document.querySelector("#status");
    new MutationObserver(() => window.__statusTexts.push(status.textContent)).observe(status, { childList: true, characterData: true, subtree: true });
  });
  await page.getByRole("button", { name: "Filter projects" }).click();
  await expect(page.getByRole("status")).toHaveText("Filtered.");
  await expect.poll(async () => (await vitals(page)).INP?.value).toBeDefined();
  await page.waitForTimeout(500);
  const { INP } = await vitals(page);
  expect(INP.value).toBeLessThanOrEqual(200);
  // The user sees that something is happening before the work runs.
  expect(await page.evaluate(() => window.__statusTexts)).toEqual(["Filtering…", "Filtered."]);
});

test("the below-the-fold image is not requested until the user scrolls towards it", async ({ page }) => {
  const requested = [];
  page.on("request", (request) => requested.push(new URL(request.url()).pathname));
  await page.goto("/good");
  await page.waitForLoadState("networkidle");
  expect(requested).not.toContain("/static/hero-1200.webp");
  await page.mouse.wheel(0, 3000);
  await expect.poll(() => requested.includes("/static/hero-1200.webp")).toBe(true);
});
