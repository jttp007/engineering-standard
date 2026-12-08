import { HttpTestingController } from "@angular/common/http/testing";
import { TestBed } from "@angular/core/testing";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { ID, project, testProviders, text } from "../testing";
import { ProjectsPage } from "./projects-page";

describe("ProjectsPage", () => {
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({ providers: testProviders });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  async function render() {
    const fixture = TestBed.createComponent(ProjectsPage);
    TestBed.tick();
    return fixture;
  }

  it("shows a loading state, then the projects as links with formatted budgets", async () => {
    const fixture = await render();
    const element: HTMLElement = fixture.nativeElement;
    expect(element.querySelector('[role="status"]')?.textContent).toContain("Loading projects");
    http.expectOne("/api/projects").flush({ projects: [project] });
    await fixture.whenStable();
    const link = element.querySelector<HTMLAnchorElement>("li a");
    expect(link?.textContent).toBe("Alpha");
    expect(link?.getAttribute("href")).toBe(`/projects/${ID}`);
    expect(text(element.querySelector("li")!)).toBe("Alpha – $1,250.50");
    expect(element.querySelector('[role="status"]')).toBeNull();
  });

  it("shows an error with a retry that sends a new request", async () => {
    const fixture = await render();
    const element: HTMLElement = fixture.nativeElement;
    http.expectOne("/api/projects").flush("down", { status: 503, statusText: "Unavailable" });
    await fixture.whenStable();
    expect(element.querySelector('[role="alert"]')?.textContent).toContain("The server answered 503.");
    element.querySelector<HTMLButtonElement>('[role="alert"] button')!.click();
    TestBed.tick();
    http.expectOne("/api/projects").flush({ projects: [project] });
    await fixture.whenStable();
    expect(element.querySelector('[role="alert"]')).toBeNull();
    expect(element.querySelector("li a")?.textContent).toBe("Alpha");
  });

  it("says so when there are no projects", async () => {
    const fixture = await render();
    http.expectOne("/api/projects").flush({ projects: [] });
    await fixture.whenStable();
    expect(text(fixture.nativeElement)).toContain("No projects yet.");
  });

  it("does not show an answer that fails the schema", async () => {
    const fixture = await render();
    http.expectOne("/api/projects").flush({ projects: [{ ...project, budgetMinor: "lots" }] });
    await fixture.whenStable();
    const element: HTMLElement = fixture.nativeElement;
    expect(element.querySelector('[role="alert"]')?.textContent).toContain("The server sent an answer we could not read.");
    expect(element.querySelector("li")).toBeNull();
  });
});
