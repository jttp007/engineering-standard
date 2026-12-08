import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { createQueryClient } from "../src/query-client.ts";
import { signOut } from "../src/session.ts";
import { TaskList } from "../src/tasks.tsx";
import { fakeNetwork, json, renderWith } from "./support.tsx";

describe("sign-out", () => {
  it("drops every cached response, aborting requests in flight, before ending the session", async () => {
    const network = fakeNetwork();
    const client = createQueryClient();
    const first = renderWith(<TaskList />, network, client);
    await waitFor(() => expect(network.calls).toHaveLength(1));
    network.calls[0]!.reply(json([{ id: "t1", title: "Alice's private task", done: false, version: 1 }]));
    await screen.findByText("Alice's private task");
    void client.refetchQueries({ queryKey: ["tasks"] });
    await waitFor(() => expect(network.calls).toHaveLength(2));
    first.unmount();

    const order: string[] = [];
    await signOut(client, async () => {
      order.push(`session ended with ${client.getQueryCache().getAll().length} cached queries`);
    });
    expect(network.calls[1]!.signal?.aborted).toBe(true);
    expect(order).toEqual(["session ended with 0 cached queries"]);

    renderWith(<TaskList />, network, client);
    expect(screen.getByRole("status").textContent).toBe("Loading tasks…");
    expect(screen.queryByText("Alice's private task")).toBeNull();
  });
});
