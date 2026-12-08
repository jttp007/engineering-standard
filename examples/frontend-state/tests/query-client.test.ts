import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../src/api.ts";
import { createQueryClient, readRetryDelay, shouldRetryRead } from "../src/query-client.ts";
import { fakeNetwork, json } from "./support.tsx";

describe("retry policy", () => {
  it("retries reads that may succeed later, at most twice", () => {
    for (const error of [new TypeError("Failed to fetch"), new ApiError(503), new ApiError(500), new ApiError(408), new ApiError(429)]) {
      expect(shouldRetryRead(0, error)).toBe(true);
      expect(shouldRetryRead(1, error)).toBe(true);
      expect(shouldRetryRead(2, error)).toBe(false);
    }
  });

  it("does not retry answers that will not change", () => {
    for (const status of [400, 401, 403, 404, 409, 422]) expect(shouldRetryRead(0, new ApiError(status))).toBe(false);
  });

  it("backs off exponentially with a cap, and honours Retry-After on 429", () => {
    expect([0, 1, 2, 3, 4, 5].map((attempt) => readRetryDelay(attempt, new ApiError(503)))).toEqual([1000, 2000, 4000, 8000, 10000, 10000]);
    expect(readRetryDelay(0, new ApiError(429, 7))).toBe(7000);
    expect(readRetryDelay(0, new ApiError(429))).toBe(1000);
  });

  it("waits for Retry-After before reading again", async () => {
    vi.useFakeTimers();
    const network = fakeNetwork();
    const client = createQueryClient();
    const result = client.fetchQuery({ queryKey: ["tasks"], queryFn: ({ signal }) => network.api.listTasks(signal) });
    await vi.waitFor(() => expect(network.calls).toHaveLength(1));
    network.calls[0]!.reply(new Response("slow down", { status: 429, headers: { "Retry-After": "5" } }));
    await vi.advanceTimersByTimeAsync(4900);
    expect(network.calls).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(200);
    expect(network.calls).toHaveLength(2);
    network.calls[1]!.reply(json([]));
    await expect(result).resolves.toEqual([]);
    vi.useRealTimers();
  });

  it("never retries a mutation", async () => {
    const network = fakeNetwork();
    const client = createQueryClient();
    const mutation = client.getMutationCache().build(client, { mutationFn: () => network.api.createProject("Apollo", "key-1") });
    const done = mutation.execute(undefined).catch((error: unknown) => error);
    await vi.waitFor(() => expect(network.calls).toHaveLength(1));
    network.calls[0]!.reply(new Response("down", { status: 503 }));
    expect(await done).toBeInstanceOf(ApiError);
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(network.calls).toHaveLength(1);
  });

  it("treats an answer that fails the schema as an error, not data", async () => {
    const network = fakeNetwork();
    const client = createQueryClient();
    const result = client.fetchQuery({ queryKey: ["tasks"], queryFn: ({ signal }) => network.api.listTasks(signal), retry: false });
    await vi.waitFor(() => expect(network.calls).toHaveLength(1));
    network.calls[0]!.reply(json([{ id: "t1", title: "Write tests", done: "yes", version: 1 }]));
    await expect(result).rejects.toThrow();
  });
});
