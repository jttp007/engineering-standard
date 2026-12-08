import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { createApi, type Fetch } from "../src/api.ts";
import { ApiProvider } from "../src/context.tsx";
import { createQueryClient } from "../src/query-client.ts";

export type Call = { method: string; url: string; body: unknown; headers: Headers; signal: AbortSignal | null; reply: (response: Response) => void; fail: (error: unknown) => void };

// A fake network: every call waits until the test answers it, so tests decide the order.
export function fakeNetwork() {
  const calls: Call[] = [];
  const fetch: Fetch = (url, init = {}) =>
    new Promise<Response>((resolve, reject) => {
      const signal = init.signal ?? null;
      signal?.addEventListener("abort", () => reject(signal.reason));
      calls.push({
        method: init.method ?? "GET",
        url,
        body: typeof init.body === "string" ? JSON.parse(init.body) : undefined,
        headers: new Headers(init.headers),
        signal,
        reply: resolve,
        fail: reject,
      });
    });
  return { calls, fetch, api: createApi(fetch) };
}

export function json(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });
}

export function renderWith(ui: ReactNode, network: ReturnType<typeof fakeNetwork>, client: QueryClient = createQueryClient()) {
  const result = render(
    <QueryClientProvider client={client}>
      <ApiProvider api={network.api}>{ui}</ApiProvider>
    </QueryClientProvider>,
  );
  return { ...result, client };
}

export const page = (names: string[], total = names.length) => ({
  items: names.map((name, index) => ({ id: `p${index}-${name}`, name, budgetMinor: 1000 })),
  total,
});
