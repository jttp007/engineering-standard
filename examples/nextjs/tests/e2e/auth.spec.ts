import { expect, test } from "@playwright/test";
import { ALICE_PROJECT, PASSWORD, signedInAs, signIn } from "./support";

test("signing in sets a host-only, HttpOnly, Secure, SameSite=Lax session cookie for eight hours", async ({ page, context }) => {
  const before = Date.now() / 1000;
  await signedInAs(page, "alice");
  await expect(page.getByText("Signed in as Alice")).toBeVisible();
  const cookie = (await context.cookies()).find((candidate) => candidate.name === "__Host-session")!;
  expect(cookie).toMatchObject({ httpOnly: true, secure: true, sameSite: "Lax", path: "/", domain: "localhost" });
  expect(cookie.value).toMatch(/^[A-Za-z0-9_-]{43}$/);
  expect(cookie.expires - before).toBeGreaterThan(8 * 3600 - 60);
  expect(cookie.expires - before).toBeLessThan(8 * 3600 + 60);
  // HttpOnly: page scripts cannot read it.
  expect(await page.evaluate(() => document.cookie)).not.toContain("__Host-session");
});

test("a wrong password and an unknown user get the same message, and the username is kept", async ({ page }) => {
  for (const username of ["alice", "nobody"]) {
    await signIn(page, username, "wrong password");
    const alert = page.getByRole("main").getByRole("alert");
    await expect(alert).toHaveText("The username or password is not correct.");
    await expect(alert).toBeFocused();
    await expect(page.getByLabel("Username")).toHaveValue(username);
    await expect(page.getByLabel("Password")).toHaveValue("");
    await expect(page).toHaveURL(/\/signin$/);
  }
});

test("empty fields are refused by the Server Function too, not only by the browser", async ({ page }) => {
  await page.goto("/signin");
  // Remove the browser's own required check to reach the server, as a script or a crafted POST would.
  await page.locator("form").evaluate((form) => form.setAttribute("novalidate", ""));
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Enter your username and password.");
});

test("after sign-in the user returns to the page they asked for", async ({ page }) => {
  await page.goto(`/projects/${ALICE_PROJECT}`);
  await expect(page).toHaveURL(`/signin?next=%2Fprojects%2F${ALICE_PROJECT}`);
  await page.getByLabel("Username").fill("alice");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(`/projects/${ALICE_PROJECT}`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Apollo");
});

for (const next of ["//evil.example/x", "https://evil.example/", "/\\evil.example"]) {
  test(`an off-site return address is replaced: ${next}`, async ({ page }) => {
    await signIn(page, "alice", PASSWORD, `/signin?next=${encodeURIComponent(next)}`);
    await expect(page).toHaveURL("/projects");
  });
}

test("a tampered hidden return address is checked on the server as well", async ({ page }) => {
  await page.goto("/signin");
  await page.locator('input[name="next"]').evaluate((input) => ((input as HTMLInputElement).value = "//evil.example"));
  await page.getByLabel("Username").fill("alice");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL("/projects");
});

test("a signed-in user who opens the sign-in page goes to their projects", async ({ page }) => {
  await signedInAs(page, "alice");
  await page.goto("/signin");
  await expect(page).toHaveURL("/projects");
});

test("five failures lock the account for the window, even against the right password", async ({ page }) => {
  for (let attempt = 1; attempt <= 5; attempt += 1) {
    await signIn(page, "carol", `wrong ${attempt}`);
    await expect(page.getByRole("main").getByRole("alert")).toHaveText("The username or password is not correct.");
  }
  await signIn(page, "carol", "wrong 6");
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Too many attempts. Wait 15 minutes, then try again.");
  // The limit is per username, case-insensitive, so a capital letter does not reset it.
  await signIn(page, "Carol", PASSWORD);
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Too many attempts. Wait 15 minutes, then try again.");
  await expect(page).toHaveURL(/\/signin$/);
});

test("signing out revokes the session on the server, not only in the browser", async ({ page, context, browser }) => {
  await signedInAs(page, "alice");
  const token = (await context.cookies()).find((cookie) => cookie.name === "__Host-session")!.value;
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL("/signin");
  expect((await context.cookies()).some((cookie) => cookie.name === "__Host-session")).toBe(false);

  // Replaying the old cookie from somewhere else does not work.
  const other = await browser.newContext();
  const response = await other.request.get("/api/projects", { headers: { Cookie: `__Host-session=${token}` } });
  expect(response.status()).toBe(401);
  await other.close();
});
