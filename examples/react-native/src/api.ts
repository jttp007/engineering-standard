// The only module that talks to the server. Every call has a deadline and can be cancelled, and
// every response is parsed with a schema before the app uses it: a phone keeps running old app
// versions for months, so the server's answers can change under it.
import { z } from 'zod';
import type { FieldErrors, ProjectInput } from './validation';

const project = z.object({
  id: z.uuid(),
  name: z.string(),
  budgetMinor: z.number().int(),
  createdAt: z.string(),
});
export type Project = z.infer<typeof project>;

export type ApiErrorKind = 'network' | 'timeout' | 'http' | 'unauthorized' | 'invalid-response';

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | undefined;
  readonly fieldErrors: FieldErrors;
  constructor(kind: ApiErrorKind, message: string, status?: number, fieldErrors: FieldErrors = {}) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

export type Api = {
  listProjects(signal?: AbortSignal): Promise<Project[]>;
  createProject(input: ProjectInput, signal?: AbortSignal): Promise<Project>;
};

// Reads the access token from secure storage (Keychain or Keystore through a library such as
// expo-secure-store), never from AsyncStorage, which is unencrypted.
export type TokenSource = () => Promise<string | null>;

const problem = z.object({ errors: z.record(z.string(), z.string()).optional() });

const NETWORK_MESSAGE = 'We could not reach the server. Check your connection and try again.';
const INVALID_MESSAGE = 'The server sent an answer we could not read.';

export function createApi(options: {
  baseUrl: string;
  token: TokenSource;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
}): Api {
  const { baseUrl, token, fetchImpl = fetch, timeoutMs = 10_000 } = options;
  if (!/^https:\/\//.test(baseUrl)) {
    // Release builds talk to the API over TLS only; ATS and Android's cleartext default enforce
    // the same thing at the platform level.
    throw new Error('The API base URL must use https.');
  }

  async function call(path: string, init: RequestInit, signal: AbortSignal | undefined): Promise<Response> {
    // AbortSignal.timeout and AbortSignal.any are not available on every React Native runtime,
    // so the deadline is a timer that aborts one controller, which the caller's signal also aborts.
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
    const onAbort = () => controller.abort();
    if (signal?.aborted) controller.abort();
    signal?.addEventListener('abort', onAbort);
    try {
      const accessToken = await token();
      const headers: Record<string, string> = { Accept: 'application/json', ...(init.headers as Record<string, string>) };
      if (accessToken !== null) headers.Authorization = `Bearer ${accessToken}`;
      const response = await fetchImpl(`${baseUrl}${path}`, { ...init, headers, signal: controller.signal });
      if (response.status === 401) {
        throw new ApiError('unauthorized', 'Your session has ended. Sign in again.', 401);
      }
      return response;
    } catch (error) {
      if (error instanceof ApiError) throw error;
      // The caller's own cancellation is not an error to show; let it through unchanged.
      if (signal?.aborted) throw error;
      if (timedOut) throw new ApiError('timeout', 'The server took too long to answer.');
      throw new ApiError('network', NETWORK_MESSAGE);
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener('abort', onAbort);
    }
  }

  async function body<T>(response: Response, schema: z.ZodType<T>): Promise<T> {
    let parsed: unknown;
    try {
      parsed = await response.json();
    } catch {
      throw new ApiError('invalid-response', INVALID_MESSAGE, response.status);
    }
    const result = schema.safeParse(parsed);
    if (!result.success) throw new ApiError('invalid-response', INVALID_MESSAGE, response.status);
    return result.data;
  }

  async function failure(response: Response): Promise<ApiError> {
    const fieldErrors: FieldErrors = {};
    try {
      const details = problem.safeParse(await response.json());
      if (details.success && details.data.errors !== undefined) {
        const { name, budget } = details.data.errors;
        if (name !== undefined) fieldErrors.name = name;
        if (budget !== undefined) fieldErrors.budget = budget;
      }
    } catch {
      // Not problem details; keep the generic message.
    }
    return new ApiError('http', `The server answered ${response.status}.`, response.status, fieldErrors);
  }

  return {
    async listProjects(signal) {
      const response = await call('/projects', {}, signal);
      if (!response.ok) throw await failure(response);
      return (await body(response, z.object({ projects: z.array(project) }))).projects;
    },
    async createProject(input, signal) {
      const response = await call(
        '/projects',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: input.name, budget: (input.budgetMinor / 100).toFixed(2) }),
        },
        signal,
      );
      if (!response.ok) throw await failure(response);
      return body(response, project);
    },
  };
}
