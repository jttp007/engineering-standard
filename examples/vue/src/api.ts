// The only module that talks to the server. Responses are parsed with a schema, not trusted,
// and every call has a deadline and can be cancelled.
import { z } from "zod";
import type { FieldErrors, ProjectInput } from "./validation.ts";

const project = z.object({
  id: z.string().uuid(),
  name: z.string(),
  budgetMinor: z.number().int(),
  createdAt: z.string(),
  notesHtml: z.string().optional(),
});
export type Project = z.infer<typeof project>;

export type ApiErrorKind = "network" | "timeout" | "http" | "invalid-response";

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | undefined;
  readonly fieldErrors: FieldErrors;
  constructor(kind: ApiErrorKind, message: string, status?: number, fieldErrors: FieldErrors = {}) {
    super(message);
    this.kind = kind;
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

export type Api = {
  listProjects(signal?: AbortSignal): Promise<Project[]>;
  getProject(id: string, signal?: AbortSignal): Promise<Project | null>;
  createProject(input: ProjectInput, signal?: AbortSignal): Promise<Project>;
};

const problem = z.object({ title: z.string().optional(), errors: z.record(z.string(), z.string()).optional() });

export function createApi(baseUrl: string, fetchImpl: typeof fetch = fetch, timeoutMs = 10_000): Api {
  async function call(path: string, init: RequestInit, signal: AbortSignal | undefined): Promise<Response> {
    const deadline = AbortSignal.timeout(timeoutMs);
    const combined = signal === undefined ? deadline : AbortSignal.any([signal, deadline]);
    try {
      return await fetchImpl(`${baseUrl}${path}`, { ...init, signal: combined, credentials: "same-origin" });
    } catch (error) {
      // The caller's own cancellation is not an error to show; let it through unchanged.
      if (signal?.aborted) throw error;
      if (deadline.aborted) throw new ApiError("timeout", "The server took too long to answer.");
      throw new ApiError("network", "We could not reach the server. Check your connection and try again.");
    }
  }

  async function body<T>(response: Response, schema: z.ZodType<T>): Promise<T> {
    let parsed: unknown;
    try {
      parsed = await response.json();
    } catch {
      throw new ApiError("invalid-response", "The server sent an answer we could not read.", response.status);
    }
    const result = schema.safeParse(parsed);
    if (!result.success) throw new ApiError("invalid-response", "The server sent an answer we could not read.", response.status);
    return result.data;
  }

  async function failure(response: Response): Promise<ApiError> {
    let fieldErrors: FieldErrors = {};
    try {
      const details = problem.safeParse(await response.json());
      if (details.success && details.data.errors !== undefined) {
        const { name, budget } = details.data.errors;
        fieldErrors = { ...(name === undefined ? {} : { name }), ...(budget === undefined ? {} : { budget }) };
      }
    } catch {
      // Not problem details; keep the generic message.
    }
    return new ApiError("http", `The server answered ${response.status}.`, response.status, fieldErrors);
  }

  return {
    async listProjects(signal) {
      const response = await call("/projects", { headers: { Accept: "application/json" } }, signal);
      if (!response.ok) throw await failure(response);
      return (await body(response, z.object({ projects: z.array(project) }))).projects;
    },
    async getProject(id, signal) {
      const response = await call(`/projects/${encodeURIComponent(id)}`, { headers: { Accept: "application/json" } }, signal);
      if (response.status === 404) return null;
      if (!response.ok) throw await failure(response);
      return body(response, project);
    },
    async createProject(input, signal) {
      const response = await call(
        "/projects",
        {
          method: "POST",
          headers: { Accept: "application/json", "Content-Type": "application/json" },
          body: JSON.stringify({ name: input.name, budget: (input.budgetMinor / 100).toFixed(2) }),
        },
        signal,
      );
      if (!response.ok) throw await failure(response);
      return body(response, project);
    },
  };
}
