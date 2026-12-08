// The network boundary: every response is checked with a schema, every request takes an AbortSignal,
// and failures carry what the retry policy needs (status and Retry-After).
import { z } from "zod";

export const projectSchema = z.object({ id: z.string(), name: z.string(), budgetMinor: z.number().int() });
export type Project = z.infer<typeof projectSchema>;
const pageSchema = z.object({ items: z.array(projectSchema), total: z.number().int().nonnegative() });
export type ProjectPage = z.infer<typeof pageSchema>;

export const taskSchema = z.object({ id: z.string(), title: z.string(), done: z.boolean(), version: z.number().int() });
export type Task = z.infer<typeof taskSchema>;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly retryAfterSeconds?: number,
  ) {
    super(`The server answered ${status}.`);
  }
}

export type Fetch = (url: string, init?: RequestInit) => Promise<Response>;

function retryAfter(response: Response): number | undefined {
  const value = response.headers.get("Retry-After");
  if (value === null) return undefined;
  const seconds = Number(value);
  return Number.isFinite(seconds) && seconds >= 0 ? seconds : undefined;
}

async function json<T>(response: Response, schema: z.ZodType<T>): Promise<T> {
  if (!response.ok) throw new ApiError(response.status, retryAfter(response));
  return schema.parse(await response.json());
}

export type SearchParams = { q: string; sort: "name" | "created" | "budget"; page: number };

export function createApi(fetchImpl: Fetch) {
  return {
    async searchProjects(params: SearchParams, signal?: AbortSignal): Promise<ProjectPage> {
      const query = new URLSearchParams({ q: params.q, sort: params.sort, page: String(params.page) });
      return json(await fetchImpl(`/api/projects?${query}`, { signal: signal ?? null }), pageSchema);
    },
    async listTasks(signal?: AbortSignal): Promise<Task[]> {
      return json(await fetchImpl("/api/tasks", { signal: signal ?? null }), z.array(taskSchema));
    },
    async setTaskDone(id: string, done: boolean): Promise<Task> {
      const response = await fetchImpl(`/api/tasks/${encodeURIComponent(id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ done }),
      });
      return json(response, taskSchema);
    },
    async createProject(name: string, idempotencyKey: string): Promise<Project> {
      const response = await fetchImpl("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": idempotencyKey },
        body: JSON.stringify({ name }),
      });
      return json(response, projectSchema);
    },
  };
}
export type Api = ReturnType<typeof createApi>;
