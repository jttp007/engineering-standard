import { QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiProvider } from "../src/context.tsx";
import { ProjectSearch, SEARCH_DEBOUNCE_MS, useCreateProject, useProjectSearch } from "../src/projects.tsx";
import { createQueryClient } from "../src/query-client.ts";
import { useTasks } from "../src/tasks.tsx";
import { fakeNetwork, json, page, renderWith } from "./support.tsx";

const searchCalls = (network: ReturnType<typeof fakeNetwork>) => network.calls.filter((call) => call.url.startsWith("/api/projects?"));

beforeEach(() => window.history.replaceState(null, "", "/projects"));
afterEach(() => vi.useRealTimers());

describe("project search", () => {
  it("shows loading, then results; an equal request from a second component is shared, not repeated", async () => {
    const network = fakeNetwork();
    function Count() {
      const search = useProjectSearch({ q: "", sort: "created", page: 1 });
      return <p>{search.data?.total ?? "-"} in total</p>;
    }
    renderWith(<><ProjectSearch /><Count /></>, network);
    expect(screen.getByRole("status").textContent).toBe("Loading projects…");
    await waitFor(() => expect(network.calls).toHaveLength(1));
    expect(network.calls[0]!.url).toBe("/api/projects?q=&sort=created&page=1");
    network.calls[0]!.reply(json(page(["Apollo", "Gemini"])));
    expect(await screen.findByText("Apollo")).toBeTruthy();
    expect(screen.getByText("2 in total")).toBeTruthy();
    expect(network.calls).toHaveLength(1);
  });

  it("debounces typing: only the term the user stopped at is fetched, and the URL is replaced, not pushed", async () => {
    const network = fakeNetwork();
    renderWith(<ProjectSearch />, network);
    await waitFor(() => expect(network.calls).toHaveLength(1));
    network.calls[0]!.reply(json(page(["Apollo"])));
    await screen.findByText("Apollo");
    const historyLength = window.history.length;
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const input = screen.getByLabelText("Search projects");
    for (const text of ["g", "ge", "gem"]) {
      fireEvent.change(input, { target: { value: text } });
      await act(() => vi.advanceTimersByTimeAsync(SEARCH_DEBOUNCE_MS - 100));
    }
    expect(searchCalls(network)).toHaveLength(1);
    await act(() => vi.advanceTimersByTimeAsync(SEARCH_DEBOUNCE_MS));
    await waitFor(() => expect(searchCalls(network)).toHaveLength(2));
    expect(network.calls[1]!.url).toBe("/api/projects?q=gem&sort=created&page=1");
    expect(window.location.search).toBe("?q=gem");
    expect(window.history.length).toBe(historyLength);
  });

  it("aborts the request for an earlier term, and a late answer for it cannot replace newer results", async () => {
    const network = fakeNetwork();
    window.history.replaceState(null, "", "/projects?q=apo");
    renderWith(<ProjectSearch />, network);
    await waitFor(() => expect(network.calls).toHaveLength(1));
    const slow = network.calls[0]!;
    fireEvent.change(screen.getByLabelText("Search projects"), { target: { value: "gem" } });
    await waitFor(() => expect(network.calls).toHaveLength(2), { timeout: 2000 });
    expect(slow.signal?.aborted).toBe(true);
    network.calls[1]!.reply(json(page(["Gemini"])));
    expect(await screen.findByText("Gemini")).toBeTruthy();
    slow.reply(json(page(["Apollo"])));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.queryByText("Apollo")).toBeNull();
    expect(screen.getByText("Gemini")).toBeTruthy();
  });

  it("pushes a history entry for a page change, keeps the old page on screen while the next loads, and Back restores it from the cache", async () => {
    const network = fakeNetwork();
    renderWith(<ProjectSearch />, network);
    await waitFor(() => expect(network.calls).toHaveLength(1));
    network.calls[0]!.reply(json(page(["Apollo"], 15)));
    await screen.findByText("Apollo");
    const historyLength = window.history.length;
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(window.location.search).toBe("?page=2");
    expect(window.history.length).toBe(historyLength + 1);
    expect(screen.getByText("Apollo")).toBeTruthy();
    expect(screen.getByRole("list", { name: "Results" }).getAttribute("aria-busy")).toBe("true");
    await waitFor(() => expect(network.calls).toHaveLength(2));
    network.calls[1]!.reply(json(page(["Gemini"], 15)));
    await screen.findByText("Gemini");
    act(() => {
      window.history.back();
    });
    await waitFor(() => expect(window.location.search).toBe(""));
    expect(await screen.findByText("Apollo")).toBeTruthy();
    expect(network.calls).toHaveLength(2);
  });

  it("a new search term starts again at page 1", async () => {
    const network = fakeNetwork();
    window.history.replaceState(null, "", "/projects?q=apo&page=3");
    renderWith(<ProjectSearch />, network);
    await waitFor(() => expect(network.calls).toHaveLength(1));
    expect(network.calls[0]!.url).toBe("/api/projects?q=apo&sort=created&page=3");
    fireEvent.change(screen.getByLabelText("Search projects"), { target: { value: "gem" } });
    await waitFor(() => expect(network.calls).toHaveLength(2), { timeout: 2000 });
    expect(network.calls[1]!.url).toBe("/api/projects?q=gem&sort=created&page=1");
    expect(window.location.search).toBe("?q=gem");
  });

  it("serves fresh cached data without a request, and stale cached data at once while it refetches", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const network = fakeNetwork();
    const client = createQueryClient();
    const first = renderWith(<ProjectSearch />, network, client);
    await waitFor(() => expect(network.calls).toHaveLength(1));
    network.calls[0]!.reply(json(page(["Apollo"])));
    await screen.findByText("Apollo");
    first.unmount();
    renderWith(<ProjectSearch />, network, client).unmount();
    expect(network.calls).toHaveLength(1);
    await act(() => vi.advanceTimersByTimeAsync(31_000));
    renderWith(<ProjectSearch />, network, client);
    expect(screen.getByText("Apollo")).toBeTruthy();
    await waitFor(() => expect(network.calls).toHaveLength(2));
    network.calls[1]!.reply(json(page(["Apollo", "Gemini"])));
    expect(await screen.findByText("Gemini")).toBeTruthy();
  });

  it("shows an error with a retry, and does not retry a 404", async () => {
    const network = fakeNetwork();
    renderWith(<ProjectSearch />, network);
    await waitFor(() => expect(network.calls).toHaveLength(1));
    network.calls[0]!.reply(new Response("no", { status: 404 }));
    expect((await screen.findByRole("alert")).textContent).toContain("The server answered 404.");
    expect(network.calls).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(network.calls).toHaveLength(2));
    network.calls[1]!.reply(json(page([])));
    expect(await screen.findByText("No projects match.")).toBeTruthy();
  });

  it("creating a project sends an idempotency key and refetches project searches only", async () => {
    const network = fakeNetwork();
    const client = createQueryClient();
    let create: ReturnType<typeof useCreateProject> | undefined;
    function Both() {
      create = useCreateProject();
      const tasks = useTasks();
      return <p>{tasks.data?.length ?? 0} tasks</p>;
    }
    render(
      <QueryClientProvider client={client}>
        <ApiProvider api={network.api}>
          <ProjectSearch />
          <Both />
        </ApiProvider>
      </QueryClientProvider>,
    );
    await waitFor(() => expect(network.calls).toHaveLength(2));
    network.calls.find((call) => call.url.startsWith("/api/projects?"))!.reply(json(page(["Apollo"])));
    network.calls.find((call) => call.url === "/api/tasks")!.reply(json([]));
    await screen.findByText("Apollo");
    act(() => create!.mutate({ name: "Gemini", key: "create-gemini-1" }));
    await waitFor(() => expect(network.calls).toHaveLength(3));
    expect(network.calls[2]!.headers.get("Idempotency-Key")).toBe("create-gemini-1");
    network.calls[2]!.reply(json({ id: "p9", name: "Gemini", budgetMinor: 0 }, 201));
    await waitFor(() => expect(network.calls).toHaveLength(4));
    expect(network.calls[3]!.url).toBe("/api/projects?q=&sort=created&page=1");
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(network.calls.filter((call) => call.url === "/api/tasks")).toHaveLength(1);
  });
});
