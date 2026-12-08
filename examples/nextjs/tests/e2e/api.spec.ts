import { expect, test, type APIRequestContext } from "@playwright/test";
import { ORIGIN } from "../../playwright.config";
import { signedInAs } from "./support";

const SAME_ORIGIN = { Origin: ORIGIN, "Content-Type": "application/json" };

async function post(request: APIRequestContext, data: string, headers: Record<string, string> = SAME_ORIGIN) {
  // A Buffer is sent as is; Playwright would JSON-encode a string that is not already valid JSON.
  return request.post("/api/projects", { headers, data: Buffer.from(data) });
}

test("without a session the API answers 401 problem details, not a redirect", async ({ request }) => {
  const response = await request.get("/api/projects", { maxRedirects: 0 });
  expect(response.status()).toBe(401);
  expect(response.headers()["content-type"]).toBe("application/problem+json");
  expect(response.headers()["cache-control"]).toBe("no-store");
  expect(await response.json()).toEqual({ type: "about:blank", title: "Sign in to continue", status: 401 });
  expect((await post(request, JSON.stringify({ name: "A", budget: "1" }))).status()).toBe(401);
});

test("GET lists only the caller's projects, as private, uncached data without owner IDs", async ({ page }) => {
  await signedInAs(page, "bob");
  const response = await page.request.get("/api/projects");
  expect(response.status()).toBe(200);
  expect(response.headers()["cache-control"]).toBe("private, no-store");
  const { projects } = (await response.json()) as { projects: Array<Record<string, unknown>> };
  expect(projects[0]).toEqual({ id: "7b2e9c14-3d6f-4a8b-b1c5-8e0f2a4d6c02", name: "Borealis", budgetMinor: 98050, createdAt: "2026-11-03T10:30:00.000Z" });
  expect(projects.map((project) => project.name)).not.toContain("Apollo");
  for (const project of projects) expect(Object.keys(project).sort()).toEqual(["budgetMinor", "createdAt", "id", "name"]);
});

test("POST creates a project and answers 201 with its location", async ({ page }) => {
  await signedInAs(page, "bob");
  const response = await post(page.request, JSON.stringify({ name: " Io ", budget: "0.07" }));
  expect(response.status()).toBe(201);
  const project = (await response.json()) as { id: string; name: string; budgetMinor: number };
  expect(project).toMatchObject({ name: "Io", budgetMinor: 7 });
  expect(response.headers()["location"]).toBe(`/api/projects/${project.id}`);
  const list = (await (await page.request.get("/api/projects")).json()) as { projects: Array<{ id: string }> };
  expect(list.projects.map((item) => item.id)).toContain(project.id);
});

test("POST refuses cross-site and Origin-less requests before reading the body", async ({ page }) => {
  await signedInAs(page, "bob");
  const body = JSON.stringify({ name: "Forged", budget: "1" });
  const attempts: Array<Record<string, string>> = [
    { Origin: "https://evil.example", "Content-Type": "application/json" },
    { Origin: "null", "Content-Type": "application/json" },
    { Origin: `${ORIGIN}.evil.example`, "Content-Type": "application/json" },
    { "Content-Type": "application/json" },
  ];
  for (const headers of attempts) {
    const response = await post(page.request, body, headers);
    expect(response.status(), JSON.stringify(headers)).toBe(403);
    expect((await response.json()).title).toBe("Cross-site request refused");
  }
  // A form post (the classic CSRF shape) is refused by the same check.
  const form = await page.request.post("/api/projects", { headers: { Origin: "https://evil.example" }, form: { name: "Forged", budget: "1" } });
  expect(form.status()).toBe(403);
  const list = (await (await page.request.get("/api/projects")).json()) as { projects: Array<{ name: string }> };
  expect(list.projects.map((item) => item.name)).not.toContain("Forged");
});

test("POST answers 415, 413, 400 and 422 for the wrong type, size, syntax and content", async ({ page }) => {
  await signedInAs(page, "bob");
  const text = await post(page.request, "name=A", { Origin: ORIGIN, "Content-Type": "text/plain" });
  expect(text.status()).toBe(415);
  const form = await post(page.request, "name=A", { Origin: ORIGIN, "Content-Type": "application/x-www-form-urlencoded" });
  expect(form.status()).toBe(415);
  expect((await post(page.request, "x".repeat(16 * 1024 + 1))).status()).toBe(413);
  const syntax = await post(page.request, "{not json");
  expect(syntax.status()).toBe(400);
  expect((await syntax.json()).title).toBe("Request body is not valid JSON");

  const invalid = await post(page.request, JSON.stringify({ name: "", budget: "1.234", ownerId: "alice" }));
  expect(invalid.status()).toBe(422);
  expect(invalid.headers()["content-type"]).toBe("application/problem+json");
  expect((await invalid.json()).errors).toEqual({
    name: "Enter a project name.",
    budget: "Enter an amount such as 1250 or 1250.50.",
    form: "Remove unknown fields: ownerId.",
  });

  const charset = await post(page.request, JSON.stringify({ name: "Ceres", budget: "3" }), { Origin: ORIGIN, "Content-Type": "application/json; charset=utf-8" });
  expect(charset.status()).toBe(201);
});

test("creation is rate-limited per user: the 21st project in a minute gets 429 with Retry-After", async ({ page }) => {
  await signedInAs(page, "dave");
  for (let index = 1; index <= 20; index += 1) {
    expect((await post(page.request, JSON.stringify({ name: `P${index}`, budget: "1" }))).status()).toBe(201);
  }
  const limited = await post(page.request, JSON.stringify({ name: "P21", budget: "1" }));
  expect(limited.status()).toBe(429);
  expect(limited.headers()["retry-after"]).toBe("60");

  // The form's Server Function shares the limit and says so in its status message.
  await page.goto("/projects");
  await page.getByLabel("Project name").fill("P22");
  await page.getByLabel("Budget in US dollars").fill("1");
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("main").getByRole("status")).toHaveText("Too many projects created; try again in a minute");
  await expect(page).toHaveURL("/projects");
});
