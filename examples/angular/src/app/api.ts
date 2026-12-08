// The only module that knows the API's URLs and shapes. Responses are parsed with a schema,
// every request has a deadline, and failures become one error type with a message to show.
import { HttpClient, HttpErrorResponse, type HttpResourceRef, httpResource } from "@angular/common/http";
import { Injectable, InjectionToken, inject } from "@angular/core";
import { firstValueFrom } from "rxjs";
import { z } from "zod";
import type { FieldErrors, ProjectInput } from "./validation";

// Zod's fast path probes `new Function("")` once. The probe is caught, but under this app's CSP and
// Trusted Types the browser still reports it as a violation, so turn the fast path off.
z.config({ jitless: true });

export const API_BASE = new InjectionToken<string>("API_BASE", { factory: () => "/api" });
export const API_TIMEOUT_MS = new InjectionToken<number>("API_TIMEOUT_MS", { factory: () => 10_000 });

const projectSchema = z.object({
  id: z.string().uuid(),
  name: z.string(),
  budgetMinor: z.number().int(),
  createdAt: z.string(),
  notesHtml: z.string().optional(),
});
export type Project = z.infer<typeof projectSchema>;
const projectListSchema = z.object({ projects: z.array(projectSchema) });

const problemSchema = z.object({ title: z.string().optional(), errors: z.record(z.string(), z.string()).optional() });

export type ApiErrorKind = "network" | "timeout" | "http" | "invalid-response";

export class ApiError extends Error {
  constructor(
    readonly kind: ApiErrorKind,
    message: string,
    readonly status?: number,
    readonly fieldErrors: FieldErrors = {},
  ) {
    super(message);
  }
}

const UNREADABLE = "The server sent an answer we could not read.";

// Turns anything an HTTP call or a resource can fail with into an ApiError.
export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (error instanceof z.ZodError) return new ApiError("invalid-response", UNREADABLE);
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      const cause: unknown = error.error;
      if (cause instanceof DOMException && cause.name === "TimeoutError") {
        return new ApiError("timeout", "The server took too long to answer.");
      }
      return new ApiError("network", "We could not reach the server. Check your connection and try again.");
    }
    const details = problemSchema.safeParse(error.error);
    let fieldErrors: FieldErrors = {};
    if (details.success && details.data.errors !== undefined) {
      const { name, budget } = details.data.errors;
      fieldErrors = { ...(name === undefined ? {} : { name }), ...(budget === undefined ? {} : { budget }) };
    }
    return new ApiError("http", `The server answered ${error.status}.`, error.status, fieldErrors);
  }
  return new ApiError("network", "Something went wrong. Try again.");
}

export function isNotFound(error: unknown): boolean {
  return error instanceof HttpErrorResponse && error.status === 404;
}

// Resources must be created in an injection context (a component field), so these are functions.
// httpResource cancels the previous request when its inputs change and when the component goes away.
export function projectsResource(): HttpResourceRef<Project[] | undefined> {
  const base = inject(API_BASE);
  const timeout = inject(API_TIMEOUT_MS);
  return httpResource(() => ({ url: `${base}/projects`, timeout }), {
    parse: (raw) => projectListSchema.parse(raw).projects,
  });
}

export function projectResource(id: () => string): HttpResourceRef<Project | undefined> {
  const base = inject(API_BASE);
  const timeout = inject(API_TIMEOUT_MS);
  return httpResource(() => ({ url: `${base}/projects/${encodeURIComponent(id())}`, timeout }), {
    parse: (raw) => projectSchema.parse(raw),
  });
}

@Injectable({ providedIn: "root" })
export class ProjectsApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE);
  private readonly timeout = inject(API_TIMEOUT_MS);

  async create(input: ProjectInput): Promise<Project> {
    let raw: unknown;
    try {
      // The API takes the budget as decimal text and applies the same rules as the form.
      const body = { name: input.name, budget: (input.budgetMinor / 100).toFixed(2) };
      raw = await firstValueFrom(this.http.post<unknown>(`${this.base}/projects`, body, { timeout: this.timeout }));
    } catch (error) {
      throw toApiError(error);
    }
    const parsed = projectSchema.safeParse(raw);
    if (!parsed.success) throw new ApiError("invalid-response", UNREADABLE);
    return parsed.data;
  }
}
