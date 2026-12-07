import { expect, test } from "@playwright/test";

const VALID = { name: "Ada Lovelace", email: "ada@example.test", password: "correct horse battery" };

async function fill(page, values) {
  await page.getByLabel("Full name").fill(values.name ?? "");
  await page.getByLabel("Email address").fill(values.email ?? "");
  await page.getByLabel("Password").fill(values.password ?? "");
}

test("a keyboard-only user can complete the form", async ({ page }) => {
  await page.goto("/signup");
  await page.getByLabel("Full name").focus();
  await page.keyboard.type(VALID.name);
  await page.keyboard.press("Tab");
  await page.keyboard.type(VALID.email);
  await page.keyboard.press("Tab");
  await page.keyboard.type(VALID.password);
  await page.keyboard.press("Enter"); // implicit submission from a text field
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Welcome, Ada Lovelace");
});

test("invalid input shows a summary, moves focus to it, links to fields, and keeps entered values", async ({ page }) => {
  await page.goto("/signup");
  await fill(page, { name: "Ada", email: "not-an-email", password: "short" });
  await page.getByRole("button", { name: "Create account" }).click();

  const summary = page.locator("#error-summary");
  await expect(summary).toBeFocused();
  await expect(summary.getByRole("heading")).toHaveText("There is a problem");
  await expect(page).toHaveTitle(/^Error: /);
  await expect(summary.getByRole("link")).toHaveCount(2);

  // Values survive a recoverable error (except the password, which is never echoed).
  await expect(page.getByLabel("Full name")).toHaveValue("Ada");
  await expect(page.getByLabel("Email address")).toHaveValue("not-an-email");
  await expect(page.getByLabel("Password")).toHaveValue("");

  // Each error is tied to its field for assistive technology.
  const email = page.getByLabel("Email address");
  await expect(email).toHaveAttribute("aria-invalid", "true");
  await expect(email).toHaveAccessibleDescription(/Error: Enter an email address in the format/);

  // An error link moves keyboard focus to the field.
  await summary.getByRole("link", { name: /email address in the format/ }).click();
  await expect(email).toBeFocused();
});

test("the same validation works with JavaScript disabled (progressive enhancement)", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto("/signup");
  await fill(page, { name: "Ada", email: "", password: "" });
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.locator("#error-summary")).toBeVisible();
  await expect(page.getByLabel("Full name")).toHaveValue("Ada");
  await fill(page, VALID);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Welcome, Ada Lovelace");
  await context.close();
});

test("the submit button is disabled and a status is announced while the request is pending", async ({ page }) => {
  await page.route("**/signup", async (route) => {
    if (route.request().method() === "POST") await new Promise((r) => setTimeout(r, 400));
    await route.continue();
  });
  await page.goto("/signup");
  await fill(page, VALID);
  const button = page.getByRole("button", { name: "Create account" });
  await button.click();
  await expect(button).toBeDisabled();
  await expect(page.getByRole("status")).toHaveText("Creating your account…");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Welcome, Ada Lovelace");
});

test("a network failure restores the form and says what happened", async ({ page }) => {
  await page.route("**/signup", (route) => (route.request().method() === "POST" ? route.abort("failed") : route.continue()));
  await page.goto("/signup");
  await fill(page, VALID);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("status")).toHaveText(/could not reach the server/);
  await expect(page.getByRole("button", { name: "Create account" })).toBeEnabled();
  await expect(page.getByLabel("Full name")).toHaveValue(VALID.name);
});

test("server rejects invalid input even when the browser checks are bypassed", async ({ request }) => {
  const response = await request.post("/signup", { form: { name: "", email: "x", password: "y" }, maxRedirects: 0 });
  expect(response.status()).toBe(422);
  expect(await response.text()).toContain("There is a problem");
});

test("server rejects oversized and wrongly typed bodies", async ({ request }) => {
  const big = await request.post("/signup", { form: { name: "a".repeat(20_000) }, maxRedirects: 0 });
  expect(big.status()).toBe(413);
  const json = await request.post("/signup", { data: { name: "x" }, maxRedirects: 0 });
  expect(json.status()).toBe(415);
});

test("loading, empty, error, and success states each have a distinct, announced presentation", async ({ page }) => {
  await page.goto("/list?state=loading");
  await expect(page.locator("#projects")).toHaveAttribute("aria-busy", "true");
  await expect(page.getByRole("status")).toHaveText("Loading projects…");

  await page.goto("/list?state=empty");
  await expect(page.getByRole("heading", { name: "No projects yet" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Create your first project" })).toBeVisible();

  await page.goto("/list?state=error");
  await expect(page.getByRole("alert")).toContainText("could not be loaded");
  await expect(page.getByRole("link", { name: "Try again" })).toBeVisible();

  await page.goto("/list");
  await expect(page.getByRole("table", { name: "Your projects" })).toBeVisible();
  await expect(page.getByRole("rowheader")).toHaveCount(2);
});
