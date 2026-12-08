import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "./api.ts";

const MAX_READ_RETRIES = 2;

// Reads are retried on failures that may pass (network errors, 408, 429, 5xx), never on other
// 4xx answers. Mutations are not retried: TanStack Query's default for mutations is no retry,
// and a repeated non-idempotent write needs an idempotency key the server honours.
export function shouldRetryRead(failureCount: number, error: unknown): boolean {
  if (failureCount >= MAX_READ_RETRIES) return false;
  if (!(error instanceof ApiError)) return true;
  return error.status === 408 || error.status === 429 || error.status >= 500;
}

// Exponential backoff with a cap; a 429 with Retry-After waits as long as the server asks.
export function readRetryDelay(attempt: number, error: unknown): number {
  if (error instanceof ApiError && error.status === 429 && error.retryAfterSeconds !== undefined) {
    return error.retryAfterSeconds * 1000;
  }
  return Math.min(1000 * 2 ** attempt, 10_000);
}

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { staleTime: 30_000, gcTime: 5 * 60_000, retry: shouldRetryRead, retryDelay: readRetryDelay },
      mutations: { retry: false },
    },
  });
}
