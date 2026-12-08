import { HttpClient, HttpErrorResponse, provideHttpClient, withXsrfConfiguration } from "@angular/common/http";
import { HttpTestingController, provideHttpClientTesting } from "@angular/common/http/testing";
import { Injector, runInInjectionContext } from "@angular/core";
import { TestBed } from "@angular/core/testing";
import { firstValueFrom } from "rxjs";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { z } from "zod";
import { ApiError, ProjectsApi, projectResource, toApiError } from "./api";

const ID = "11111111-1111-4111-8111-111111111111";
const project = { id: ID, name: "Alpha", budgetMinor: 125050, createdAt: "2026-12-08T10:00:00Z" };

describe("ProjectsApi", () => {
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withXsrfConfiguration({ cookieName: "XSRF-TOKEN", headerName: "X-XSRF-TOKEN" })), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => {
    http.verify();
    document.cookie = "XSRF-TOKEN=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
  });

  it("posts the parsed input to the API with a deadline and returns the checked answer", async () => {
    const created = TestBed.inject(ProjectsApi).create({ name: "Alpha", budgetMinor: 125050 });
    const request = http.expectOne("/api/projects");
    expect(request.request.method).toBe("POST");
    expect(request.request.body).toEqual({ name: "Alpha", budget: "1250.50" });
    expect(request.request.timeout).toBe(10_000);
    request.flush(project, { status: 201, statusText: "Created" });
    await expect(created).resolves.toEqual(project);
  });

  it("treats an answer that fails the schema as unreadable, not as data", async () => {
    const created = TestBed.inject(ProjectsApi).create({ name: "Alpha", budgetMinor: 1 });
    http.expectOne("/api/projects").flush({ ...project, id: "not-a-uuid" });
    await expect(created).rejects.toMatchObject({ kind: "invalid-response", message: "The server sent an answer we could not read." });
  });

  it("maps 422 problem details to name and budget errors only", async () => {
    const created = TestBed.inject(ProjectsApi).create({ name: "Alpha", budgetMinor: 1 });
    http
      .expectOne("/api/projects")
      .flush({ title: "Invalid", errors: { name: "Name taken.", budget: "Too high.", role: "admin" } }, { status: 422, statusText: "Unprocessable" });
    const error = await created.catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ kind: "http", status: 422, fieldErrors: { name: "Name taken.", budget: "Too high." } });
    expect((error as ApiError).fieldErrors).not.toHaveProperty("role");
  });

  it("reports a network failure as one the user can retry", async () => {
    const created = TestBed.inject(ProjectsApi).create({ name: "Alpha", budgetMinor: 1 });
    http.expectOne("/api/projects").error(new ProgressEvent("error"));
    await expect(created).rejects.toMatchObject({ kind: "network" });
  });

  it("sends the XSRF token on state-changing same-origin requests only", async () => {
    document.cookie = "XSRF-TOKEN=token-123; path=/";
    const client = TestBed.inject(HttpClient);
    void firstValueFrom(client.post("/api/projects", {}));
    void firstValueFrom(client.get("/api/projects"));
    void firstValueFrom(client.post("https://elsewhere.example/api", {}));
    // Protocol-relative URLs leaked the token before 21.0.1 and 20.3.14 (GHSA-58c5-g7wp-6w37).
    void firstValueFrom(client.post("//elsewhere.example/api", {}));
    expect(http.expectOne((r) => r.method === "POST" && r.url === "/api/projects").request.headers.get("X-XSRF-TOKEN")).toBe("token-123");
    expect(http.expectOne((r) => r.method === "GET").request.headers.has("X-XSRF-TOKEN")).toBe(false);
    expect(http.expectOne("https://elsewhere.example/api").request.headers.has("X-XSRF-TOKEN")).toBe(false);
    expect(http.expectOne("//elsewhere.example/api").request.headers.has("X-XSRF-TOKEN")).toBe(false);
  });

  it("encodes the project ID into the path", () => {
    const injector = TestBed.inject(Injector);
    const ref = runInInjectionContext(injector, () => projectResource(() => "../admin?x=1"));
    TestBed.tick();
    const request = http.expectOne("/api/projects/..%2Fadmin%3Fx%3D1");
    request.flush(project);
    ref.destroy();
  });
});

describe("toApiError", () => {
  it("tells a deadline apart from a network failure", () => {
    const timedOut = new HttpErrorResponse({ status: 0, error: new DOMException("signal timed out", "TimeoutError") });
    expect(toApiError(timedOut)).toMatchObject({ kind: "timeout", message: "The server took too long to answer." });
    expect(toApiError(new HttpErrorResponse({ status: 0, error: new TypeError("Failed to fetch") }))).toMatchObject({ kind: "network" });
  });

  it("reports schema failures, other statuses and unknown errors with messages the UI can show", () => {
    expect(toApiError(new z.ZodError([]))).toMatchObject({ kind: "invalid-response" });
    expect(toApiError(new HttpErrorResponse({ status: 503, error: "busy" }))).toMatchObject({ kind: "http", status: 503, message: "The server answered 503.", fieldErrors: {} });
    expect(toApiError(new Error("boom")).message).toBe("Something went wrong. Try again.");
  });
});
