import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createRef, useState } from "react";
import { describe, expect, test, vi } from "vitest";
import { ProjectList, type Project } from "../src/features/projects";
import { Button, ExternalLink, safeExternalUrl, Tabs, TextField } from "../src/ui";

const describedText = (element: HTMLElement) =>
  (element.getAttribute("aria-describedby") ?? "")
    .split(" ")
    .filter(Boolean)
    .map((id) => document.getElementById(id)?.textContent)
    .join(" | ");

describe("Button", () => {
  test("defaults to type=button, so it does not submit the form it sits in", async () => {
    const onSubmit = vi.fn((event: SubmitEvent) => event.preventDefault());
    render(<form onSubmit={(e) => onSubmit(e.nativeEvent as SubmitEvent)}><Button>Add row</Button><Button type="submit">Save</Button></form>);
    await userEvent.click(screen.getByRole("button", { name: "Add row" }));
    expect(onSubmit).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  test("maps one variant prop to one class and forwards the ref and native attributes", () => {
    const ref = createRef<HTMLButtonElement>();
    render(<Button ref={ref} variant="danger" aria-describedby="why" data-testid="delete" className="wide">Delete</Button>);
    const button = screen.getByRole("button", { name: "Delete" });
    expect(ref.current).toBe(button);
    expect(button.className).toBe("button button--danger wide");
    expect(button.getAttribute("aria-describedby")).toBe("why");
    expect(button.dataset["testid"]).toBe("delete");
  });
});

describe("TextField", () => {
  test("labels the input and describes it with the hint and the error, in that order", () => {
    render(<TextField label="Budget" hint="In dollars." error="Enter a number." />);
    const input = screen.getByRole("textbox", { name: "Budget" });
    expect(input.getAttribute("aria-invalid")).toBe("true");
    expect(describedText(input)).toBe("In dollars. | Error: Enter a number.");
  });

  test("without a hint or error it adds no description and is not marked invalid", () => {
    render(<TextField label="Name" />);
    const input = screen.getByRole("textbox", { name: "Name" });
    expect(input.hasAttribute("aria-describedby")).toBe(false);
    expect(input.hasAttribute("aria-invalid")).toBe(false);
  });

  test("keeps a caller's id and aria-describedby, and gives two fields distinct ids", () => {
    render(<><p id="policy">See the budget policy.</p><TextField label="Budget" id="budget" hint="In dollars." aria-describedby="policy" /><TextField label="Other" /><TextField label="Third" /></>);
    const budget = screen.getByRole("textbox", { name: "Budget" });
    expect(budget.id).toBe("budget");
    expect(describedText(budget)).toBe("In dollars. | See the budget policy.");
    expect(screen.getByRole("textbox", { name: "Other" }).id).not.toBe(screen.getByRole("textbox", { name: "Third" }).id);
  });
});

function renderTabs(props: { onValueChange?: (v: string) => void; value?: string } = {}) {
  return render(
    <Tabs defaultValue="one" {...props}>
      <Tabs.List label="Sections">
        <Tabs.Tab value="one">One</Tabs.Tab>
        <Tabs.Tab value="two">Two</Tabs.Tab>
        <Tabs.Tab value="three" disabled>Three</Tabs.Tab>
        <Tabs.Tab value="four">Four</Tabs.Tab>
      </Tabs.List>
      <Tabs.Panel value="one">Panel one</Tabs.Panel>
      <Tabs.Panel value="two">Panel two</Tabs.Panel>
      <Tabs.Panel value="three">Panel three</Tabs.Panel>
      <Tabs.Panel value="four">Panel four</Tabs.Panel>
    </Tabs>,
  );
}

describe("Tabs", () => {
  test("exposes tablist, tab and tabpanel roles linked to each other", () => {
    renderTabs();
    expect(screen.getByRole("tablist", { name: "Sections" })).toBeTruthy();
    const tab = screen.getByRole("tab", { name: "One" });
    const panel = screen.getByRole("tabpanel", { name: "One" });
    expect(tab.getAttribute("aria-controls")).toBe(panel.id);
    expect(tab.getAttribute("aria-selected")).toBe("true");
    expect(screen.getAllByRole("tabpanel")).toHaveLength(1);
  });

  test("only the selected tab is in the tab sequence", async () => {
    render(<><button type="button">Before</button></>);
    renderTabs();
    await userEvent.tab();
    await userEvent.tab();
    expect(document.activeElement).toBe(screen.getByRole("tab", { name: "One" }));
    await userEvent.tab();
    expect(document.activeElement).toBe(screen.getByRole("tabpanel", { name: "One" }));
  });

  test("arrow keys move and select, skip disabled tabs, and wrap; Home and End jump", async () => {
    renderTabs();
    screen.getByRole("tab", { name: "One" }).focus();
    const selected = () => screen.getByRole("tab", { selected: true }).textContent;
    await userEvent.keyboard("{ArrowRight}");
    expect(selected()).toBe("Two");
    expect(screen.getByRole("tabpanel").textContent).toBe("Panel two");
    await userEvent.keyboard("{ArrowRight}");
    expect(selected()).toBe("Four");
    await userEvent.keyboard("{ArrowRight}");
    expect(selected()).toBe("One");
    await userEvent.keyboard("{ArrowLeft}");
    expect(selected()).toBe("Four");
    await userEvent.keyboard("{Home}");
    expect(selected()).toBe("One");
    await userEvent.keyboard("{End}");
    expect(selected()).toBe("Four");
    expect(document.activeElement).toBe(screen.getByRole("tab", { name: "Four" }));
  });

  test("controlled: the parent owns the value and is told about each request", async () => {
    const onValueChange = vi.fn();
    renderTabs({ value: "one", onValueChange });
    await userEvent.click(screen.getByRole("tab", { name: "Two" }));
    expect(onValueChange).toHaveBeenCalledWith("two");
    expect(screen.getByRole("tab", { selected: true }).textContent).toBe("One");

    function Parent() {
      const [value, setValue] = useState("one");
      return <><p>Showing {value}</p>{renderTabsElement(value, setValue)}</>;
    }
    const renderTabsElement = (value: string, set: (v: string) => void) => (
      <Tabs value={value} onValueChange={set}>
        <Tabs.List label="Controlled"><Tabs.Tab value="one">Uno</Tabs.Tab><Tabs.Tab value="two">Dos</Tabs.Tab></Tabs.List>
        <Tabs.Panel value="one">1</Tabs.Panel><Tabs.Panel value="two">2</Tabs.Panel>
      </Tabs>
    );
    render(<Parent />);
    expect(screen.getByRole("tab", { name: "Uno" }).getAttribute("aria-selected")).toBe("true");
    await userEvent.click(screen.getByRole("tab", { name: "Dos" }));
    expect(screen.getByText("Showing two")).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Dos" }).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("tabpanel", { name: "Dos" }).textContent).toBe("2");
  });

  test("a tab outside <Tabs> fails loudly instead of rendering a broken widget", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    expect(() => render(<Tabs.Tab value="x">X</Tabs.Tab>)).toThrow(/must be inside <Tabs>/);
  });
});

describe("ExternalLink", () => {
  test("opens http and https links in a new tab without giving the page a reference to the opener", () => {
    render(<ExternalLink href="https://example.com/docs">Docs</ExternalLink>);
    // dom-accessibility-api drops the space before the hidden text; the browser test checks the
    // exact name Chromium computes.
    const link = screen.getByRole("link", { name: /^Docs ?\(opens in a new tab\)$/ });
    expect(link.getAttribute("href")).toBe("https://example.com/docs");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
  });

  test.each(["javascript:alert(1)", " JavaScript:alert(1)", "data:text/html,<script>alert(1)</script>", "/relative", "//example.com", "mailto:a@example.com"])(
    "renders %s as text, not a link",
    (href) => {
      render(<ExternalLink href={href}>Docs</ExternalLink>);
      expect(screen.queryByRole("link")).toBeNull();
      expect(screen.getByText("Docs")).toBeTruthy();
      expect(safeExternalUrl(href)).toBeUndefined();
    },
  );
});

describe("ProjectList", () => {
  const projects: Project[] = [{ id: "a", name: "Atlas", owner: "Platform", docsUrl: "https://example.com/a" }];

  test("shows a status while loading, then the projects", async () => {
    render(<ProjectList load={() => Promise.resolve(projects)} />);
    expect(screen.getByRole("status").textContent).toBe("Loading projects…");
    expect(await screen.findByRole("heading", { name: "Atlas" })).toBeTruthy();
    expect(screen.getByRole("article", { name: "Atlas" })).toBeTruthy();
  });

  test("shows an empty state", async () => {
    render(<ProjectList load={() => Promise.resolve([])} />);
    expect(await screen.findByText("No projects yet.")).toBeTruthy();
  });

  test("shows an alert with a retry that loads again", async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error("down")).mockResolvedValueOnce(projects);
    render(<ProjectList load={load} />);
    expect((await screen.findByRole("alert")).textContent).toMatch(/could not be loaded/);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "Atlas" })).toBeTruthy();
    expect(load).toHaveBeenCalledTimes(2);
  });

  test("a slow, older load that fails after a newer one succeeded does not replace the result", async () => {
    let rejectOld: (error: Error) => void = () => {};
    const oldLoad = () => new Promise<Project[]>((_, reject) => { rejectOld = reject; });
    const { rerender } = render(<ProjectList load={oldLoad} />);
    rerender(<ProjectList load={() => Promise.resolve(projects)} />);
    expect(await screen.findByRole("heading", { name: "Atlas" })).toBeTruthy();
    await act(async () => rejectOld(new Error("aborted")));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByRole("heading", { name: "Atlas" })).toBeTruthy();
  });

  test("aborts the load on unmount and shows no error for the abort", async () => {
    let signal: AbortSignal | undefined;
    let reject: (error: Error) => void = () => {};
    const { unmount } = render(<ProjectList load={(s) => { signal = s; return new Promise((_, r) => { reject = r; }); }} />);
    unmount();
    expect(signal?.aborted).toBe(true);
    await act(async () => reject(new Error("aborted")));
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
