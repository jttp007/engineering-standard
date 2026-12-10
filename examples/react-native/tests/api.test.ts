import { ApiError, createApi } from '../src/api';
import { PROJECT } from './fakes';

const BASE = 'https://api.example.com';

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

function api(fetchImpl: typeof fetch, token: string | null = 'token-123', timeoutMs = 10_000) {
  return createApi({ baseUrl: BASE, token: async () => token, fetchImpl, timeoutMs });
}

async function failureOf(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    if (error instanceof ApiError) return error;
    throw error;
  }
  throw new Error('expected the call to fail');
}

describe('createApi', () => {
  afterEach(() => jest.useRealTimers());

  it('refuses a base URL that is not https', () => {
    expect(() => createApi({ baseUrl: 'http://api.example.com', token: async () => null })).toThrow('https');
  });

  it('sends the token from secure storage as a Bearer header, and no header without one', async () => {
    const fetchImpl = jest.fn(async () => json({ projects: [PROJECT] }));
    await expect(api(fetchImpl).listProjects()).resolves.toEqual([PROJECT]);
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`${BASE}/projects`);
    expect(init.headers).toEqual({ Accept: 'application/json', Authorization: 'Bearer token-123' });
    expect(init.signal).toBeDefined();

    await api(fetchImpl, null).listProjects();
    const [, second] = fetchImpl.mock.calls[1] as unknown as [string, RequestInit];
    expect(second.headers).toEqual({ Accept: 'application/json' });
  });

  it('treats an answer that does not match the schema as an error, not as data', async () => {
    const wrongShape = jest.fn(async () => json({ projects: [{ ...PROJECT, budgetMinor: '1250' }] }));
    expect((await failureOf(api(wrongShape).listProjects())).kind).toBe('invalid-response');
    const notJson = jest.fn(async () => new Response('<html>', { status: 200 }));
    expect((await failureOf(api(notJson).listProjects())).kind).toBe('invalid-response');
  });

  it('turns 401 into a sign-in-again error and other statuses into http errors', async () => {
    const unauthorized = await failureOf(api(jest.fn(async () => json({}, 401))).listProjects());
    expect(unauthorized.kind).toBe('unauthorized');
    const server = await failureOf(api(jest.fn(async () => json({}, 503))).listProjects());
    expect(server).toMatchObject({ kind: 'http', status: 503, message: 'The server answered 503.' });
  });

  it('sends the budget as decimal text and maps 422 field errors onto the form fields only', async () => {
    const fetchImpl = jest.fn(async () => json({ errors: { name: 'Taken.', budget: 'Too high.', role: 'ignored' } }, 422));
    const error = await failureOf(api(fetchImpl).createProject({ name: 'Apollo', budgetMinor: 125050 }));
    expect(error.fieldErrors).toEqual({ name: 'Taken.', budget: 'Too high.' });
    const [, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual({ name: 'Apollo', budget: '1250.50' });
    expect(init.headers).toMatchObject({ 'Content-Type': 'application/json', Authorization: 'Bearer token-123' });
  });

  it('tells a network failure from a deadline', async () => {
    const offline = await failureOf(api(jest.fn(async () => Promise.reject(new TypeError('Network request failed')))).listProjects());
    expect(offline.kind).toBe('network');

    jest.useFakeTimers();
    const hanging = jest.fn(
      (_url: unknown, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(new Error('aborted')));
        }),
    );
    const pending = failureOf(api(hanging as unknown as typeof fetch, 'token', 5_000).listProjects());
    await jest.advanceTimersByTimeAsync(5_000);
    expect((await pending).kind).toBe('timeout');
  });

  it("lets the caller's own cancellation through unchanged", async () => {
    const cancelled = new Error('The operation was aborted.');
    const fetchImpl = jest.fn(
      (_url: unknown, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(cancelled));
        }),
    );
    const controller = new AbortController();
    const call = api(fetchImpl as unknown as typeof fetch).listProjects(controller.signal);
    await Promise.resolve();
    await Promise.resolve();
    controller.abort();
    await expect(call).rejects.toBe(cancelled);
  });
});
