import { HttpTestingController } from "@angular/common/http/testing";
import { TestBed } from "@angular/core/testing";
import { Router } from "@angular/router";
import axe from "axe-core";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ID, project, testProviders, text } from "../testing";
import { NewProjectPage } from "./new-project-page";

describe("NewProjectPage", () => {
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({ providers: testProviders });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => {
    http.verify();
    document.body.innerHTML = "";
  });

  async function render() {
    const fixture = TestBed.createComponent(NewProjectPage);
    document.body.appendChild(fixture.nativeElement);
    await fixture.whenStable();
    const element: HTMLElement = fixture.nativeElement;
    const name = element.querySelector<HTMLInputElement>("#project-name")!;
    const budget = element.querySelector<HTMLInputElement>("#project-budget")!;
    const type = async (input: HTMLInputElement, value: string) => {
      input.value = value;
      input.dispatchEvent(new Event("input"));
      await fixture.whenStable();
    };
    const submit = async () => {
      element.querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
      await fixture.whenStable();
    };
    return { fixture, element, name, budget, type, submit };
  }

  it("reports nothing before the user acts; leaving a field shows its error, the summary waits for submission", async () => {
    const { element, name, budget, fixture } = await render();
    expect(element.querySelector(".error-summary")).toBeNull();
    expect(element.querySelectorAll(".error")).toHaveLength(0);
    expect(name.hasAttribute("aria-invalid")).toBe(false);
    name.dispatchEvent(new Event("blur"));
    await fixture.whenStable();
    expect(document.getElementById("project-name-error")?.textContent).toBe("Enter a project name.");
    expect(name.getAttribute("aria-invalid")).toBe("true");
    expect(budget.hasAttribute("aria-invalid")).toBe(false);
    expect(element.querySelector(".error-summary")).toBeNull();
  });

  it("checks the rules before sending, then shows a focused, linked summary and marks each field", async () => {
    const { element, name, budget, type, submit, fixture } = await render();
    await type(budget, "12.345");
    await submit();
    http.expectNone("/api/projects");
    const summary = element.querySelector<HTMLElement>(".error-summary")!;
    expect(document.activeElement).toBe(summary);
    expect([...summary.querySelectorAll("a")].map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Enter a project name.", "#project-name"],
      ["Enter an amount such as 1250 or 1250.50.", "#project-budget"],
    ]);
    expect(name.getAttribute("aria-invalid")).toBe("true");
    expect(document.getElementById(name.getAttribute("aria-describedby")!)?.textContent).toBe("Enter a project name.");
    expect(budget.value).toBe("12.345");
    summary.querySelectorAll("a")[1]!.click();
    expect(document.activeElement).toBe(budget);
    await fixture.whenStable();
    const results = await axe.run(element, { rules: { "color-contrast": { enabled: false } } });
    expect(results.violations.map((v) => v.id)).toEqual([]);
  });

  it("sends the parsed input once and opens the new project", async () => {
    const { name, budget, type, submit } = await render();
    const navigate = vi.spyOn(TestBed.inject(Router), "navigate").mockResolvedValue(true);
    await type(name, "  Alpha  ");
    await type(budget, "1250.5");
    await submit();
    const request = http.expectOne("/api/projects");
    expect(request.request.body).toEqual({ name: "Alpha", budget: "1250.50" });
    request.flush(project, { status: 201, statusText: "Created" });
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith(["/projects", ID]));
  });

  it("shows the server's field errors in the fields and the summary", async () => {
    const { element, name, budget, type, submit, fixture } = await render();
    await type(name, "Alpha");
    await type(budget, "10");
    await submit();
    http
      .expectOne("/api/projects")
      .flush({ title: "Invalid", errors: { name: "A project with this name exists." } }, { status: 422, statusText: "Unprocessable" });
    await vi.waitFor(() => expect(element.querySelector(".error-summary")).not.toBeNull());
    await fixture.whenStable();
    expect(text(element.querySelector(".error-summary ul")!)).toBe("A project with this name exists.");
    expect(document.getElementById("project-name-error")?.textContent).toBe("A project with this name exists.");
    expect(name.getAttribute("aria-invalid")).toBe("true");
    expect(document.activeElement).toBe(element.querySelector(".error-summary"));
  });

  it("shows other failures as a status message and clears it on the next attempt", async () => {
    const { element, name, budget, type, submit, fixture } = await render();
    await type(name, "Alpha");
    await type(budget, "10");
    await submit();
    http.expectOne("/api/projects").flush("busy", { status: 503, statusText: "Unavailable" });
    await vi.waitFor(() => expect(element.querySelector('[role="status"]')?.textContent).toBe("The server answered 503."));
    await submit();
    await fixture.whenStable();
    expect(element.querySelector('[role="status"]')).toBeNull();
    http.expectOne("/api/projects").flush(project, { status: 201, statusText: "Created" });
  });

  it("disables the button while saving and ignores a second submission", async () => {
    const { element, name, budget, type, submit } = await render();
    vi.spyOn(TestBed.inject(Router), "navigate").mockResolvedValue(true);
    await type(name, "Alpha");
    await type(budget, "10");
    await submit();
    const button = element.querySelector<HTMLButtonElement>('button[type="submit"]')!;
    expect(button.disabled).toBe(true);
    expect(button.textContent?.trim()).toBe("Saving…");
    await submit();
    http.expectOne("/api/projects").flush(project, { status: 201, statusText: "Created" });
  });
});
