import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TaskList } from "../src/tasks.tsx";
import { fakeNetwork, json, renderWith } from "./support.tsx";

const TASKS = [
  { id: "t1", title: "Write tests", done: false, version: 1 },
  { id: "t2", title: "Ship", done: false, version: 1 },
];

async function loaded() {
  const network = fakeNetwork();
  const view = renderWith(<TaskList />, network);
  await waitFor(() => expect(network.calls).toHaveLength(1));
  network.calls[0]!.reply(json(TASKS));
  await screen.findByText("Write tests");
  const box = (name: string) => screen.getByRole("checkbox", { name }) as HTMLInputElement;
  return { network, view, box };
}

describe("optimistic task updates", () => {
  it("applies the change at once, sends it, then keeps the server's version and refetches", async () => {
    const { network, box } = await loaded();
    fireEvent.click(box("Write tests"));
    // Shown before the server has answered.
    await waitFor(() => expect(box("Write tests").checked).toBe(true));
    await waitFor(() => expect(network.calls).toHaveLength(2));
    expect(network.calls[1]).toMatchObject({ method: "PATCH", url: "/api/tasks/t1", body: { done: true } });
    network.calls[1]!.reply(json({ id: "t1", title: "Write tests (reviewed)", done: true, version: 2 }));
    expect(await screen.findByText("Write tests (reviewed)")).toBeTruthy();
    await waitFor(() => expect(network.calls).toHaveLength(3));
    expect(network.calls[2]!.url).toBe("/api/tasks");
    network.calls[2]!.reply(json([{ ...TASKS[0], title: "Write tests (reviewed)", done: true, version: 2 }, TASKS[1]]));
    await waitFor(() => expect(box("Write tests (reviewed)").checked).toBe(true));
  });

  it("encodes the task ID into the path", async () => {
    const network = fakeNetwork();
    const sent = network.api.setTaskDone("../admin?x=1", true).catch(() => undefined);
    expect(network.calls[0]!.url).toBe("/api/tasks/..%2Fadmin%3Fx%3D1");
    network.calls[0]!.reply(new Response("no", { status: 404 }));
    await sent;
  });

  it("rolls back on failure and says so in text", async () => {
    const { network, box } = await loaded();
    fireEvent.click(box("Write tests"));
    // Shown before the server has answered.
    await waitFor(() => expect(box("Write tests").checked).toBe(true));
    await waitFor(() => expect(network.calls).toHaveLength(2));
    network.calls[1]!.reply(new Response("conflict", { status: 409 }));
    await waitFor(() => expect(box("Write tests").checked).toBe(false));
    expect(screen.getByRole("status").textContent).toBe("“Write tests” could not be updated. It is back as it was.");
    await waitFor(() => expect(network.calls).toHaveLength(3));
    expect(network.calls[2]!.url).toBe("/api/tasks");
  });

  it("cancels a read in flight so an older list cannot overwrite the change", async () => {
    const { network, view, box } = await loaded();
    void view.client.refetchQueries({ queryKey: ["tasks"] });
    await waitFor(() => expect(network.calls).toHaveLength(2));
    const olderRead = network.calls[1]!;
    fireEvent.click(box("Ship"));
    await waitFor(() => expect(olderRead.signal?.aborted).toBe(true));
    olderRead.reply(json(TASKS));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(box("Ship").checked).toBe(true);
  });
});
