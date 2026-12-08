import { describe, expect, test, vi } from "vitest";
import { ApiError, createApi } from "../../src/api.ts";

const PROJECT = { id: "0f4a7d52-8c1e-4b6a-9e3d-2a5b7c9d1e01", name: "Apollo", budgetMinor: 1250000, createdAt: "2026-11-02T09:00:00.000Z" };

function respond(status: number, body: unknown, contentType = "application/json") {
  return vi.fn(async () => new Response(typeof body === "string" ? body : JSON.stringify(body), { status, headers: { "Content-Type": contentType } }));
}

async function rejection(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise;
  } catch (error) {
    return error;
  }
  throw new Error("expected a rejection");
}

describe("createApi", () => {
  test("lists projects with same-origin credentials and a signal", async () => {
    const fetchImpl = respond(200, { projects: [PROJECT] });
    expect(await createApi("/api", fetchImpl).listProjects()).toEqual([PROJECT]);
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/projects");
    expect(init.credentials).toBe("same-origin");
    expect(init.signal).toBeInstanceOf(AbortSignal);
  });

  test("an answer that does not match the schema is an error, not data", async () => {
    for (const body of [{ projects: [{ ...PROJECT, budgetMinor: "12" }] }, { items: [] }, "<html>"]) {
      const error = await rejection(createApi("/api", respond(200, body)).listProjects());
      expect(error).toBeInstanceOf(ApiError);
      expect((error as ApiError).kind).toBe("invalid-response");
    }
  });

  test("a 404 for one project is null; other failures are errors with the status", async () => {
    expect(await createApi("/api", respond(404, { title: "Not found" })).getProject("x")).toBeNull();
    const error = (await rejection(createApi("/api", respond(500, "oops", "text/plain")).getProject("x"))) as ApiError;
    expect([error.kind, error.status]).toEqual(["http", 500]);
  });

  test("the ID is encoded into the path", async () => {
    const fetchImpl = respond(404, {});
    await createApi("/api", fetchImpl).getProject("../admin?x=1");
    expect((fetchImpl.mock.calls[0] as unknown as [string])[0]).toBe("/api/projects/..%2Fadmin%3Fx%3D1");
  });

  test("create sends JSON with the budget as decimal text and maps 422 field errors", async () => {
    const created = respond(201, PROJECT);
    await createApi("/api", created).createProject({ name: "Apollo", budgetMinor: 125050 });
    const [, init] = created.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({ name: "Apollo", budget: "1250.50" });

    const invalid = respond(422, { title: "Invalid", errors: { name: "Taken.", budget: "Too high.", ownerId: "ignored" } }, "application/problem+json");
    const error = (await rejection(createApi("/api", invalid).createProject({ name: "A", budgetMinor: 1 }))) as ApiError;
    expect(error.status).toBe(422);
    expect(error.fieldErrors).toEqual({ name: "Taken.", budget: "Too high." });
  });

  test("a network failure and a deadline are told apart", async () => {
    const offline = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    expect(((await rejection(createApi("/api", offline).listProjects())) as ApiError).kind).toBe("network");

    const hang = vi.fn((_url: string, init: RequestInit) => new Promise<Response>((_resolve, reject) => {
      init.signal!.addEventListener("abort", () => reject(init.signal!.reason));
    }));
    const error = (await rejection(createApi("/api", hang as unknown as typeof fetch, 20).listProjects())) as ApiError;
    expect([error.kind, error.message]).toEqual(["timeout", "The server took too long to answer."]);
  });

  test("the caller's own cancellation passes through unchanged, so it is not shown as an error", async () => {
    const hang = vi.fn((_url: string, init: RequestInit) => new Promise<Response>((_resolve, reject) => {
      init.signal!.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
    }));
    const controller = new AbortController();
    const pending = createApi("/api", hang as unknown as typeof fetch).listProjects(controller.signal);
    controller.abort();
    const error = await rejection(pending);
    expect(error).not.toBeInstanceOf(ApiError);
    expect((error as DOMException).name).toBe("AbortError");
  });
});
