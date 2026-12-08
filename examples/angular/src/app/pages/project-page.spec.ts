import { HttpTestingController } from "@angular/common/http/testing";
import { TestBed } from "@angular/core/testing";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { ID, OTHER_ID, project, testProviders, text } from "../testing";
import { ProjectPage } from "./project-page";

const HOSTILE =
  '<p>Plan <strong>A</strong> <a href="https://example.com/spec">spec</a> <a href="javascript:alert(1)">run</a> ' +
  '<img src="x" onerror="window.__pwned = true"> <span style="position:fixed" onclick="steal()">s</span></p>' +
  '<script>window.__pwned = true</script><iframe src="https://evil.example"></iframe>' +
  '<form action="https://evil.example"><input name="password"></form><svg><a href="javascript:alert(2)">svg</a></svg>';

describe("ProjectPage", () => {
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({ providers: testProviders });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  async function render(id: string) {
    const fixture = TestBed.createComponent(ProjectPage);
    fixture.componentRef.setInput("id", id);
    TestBed.tick();
    return fixture;
  }

  it("renders notes through Angular's sanitizer: markup kept, script and handlers removed", async () => {
    const fixture = await render(ID);
    http.expectOne(`/api/projects/${ID}`).flush({ ...project, notesHtml: HOSTILE });
    await fixture.whenStable();
    const notes: HTMLElement = fixture.nativeElement.querySelector(".notes");
    expect(notes.querySelector("strong")?.textContent).toBe("A");
    expect(notes.querySelector('a[href="https://example.com/spec"]')).not.toBeNull();
    expect(notes.innerHTML).not.toMatch(/<script|<iframe|<form|<input|<svg|onerror|onclick|style=/i);
    expect(notes.querySelector('a[href^="javascript:"]')).toBeNull();
    expect((window as { __pwned?: boolean }).__pwned).toBeUndefined();
    expect(fixture.nativeElement.querySelector("h1")?.textContent).toBe("Alpha");
  });

  it("answers a missing project with a not-found heading, not an error", async () => {
    const fixture = await render(ID);
    http.expectOne(`/api/projects/${ID}`).flush({ title: "Not found" }, { status: 404, statusText: "Not Found" });
    await fixture.whenStable();
    expect(text(fixture.nativeElement.querySelector("h1"))).toBe("Project not found");
    expect(fixture.nativeElement.querySelector('[role="alert"]')).toBeNull();
  });

  it("does not show an answer that fails the schema", async () => {
    const fixture = await render(ID);
    http.expectOne(`/api/projects/${ID}`).flush({ ...project, name: 42 });
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('[role="alert"]')?.textContent).toContain("The server sent an answer we could not read.");
    expect(text(fixture.nativeElement.querySelector("h1"))).toBe("Project");
  });

  it("cancels the request for the previous ID when the ID changes, and ignores its answer", async () => {
    const fixture = await render(ID);
    const first = http.expectOne(`/api/projects/${ID}`);
    fixture.componentRef.setInput("id", OTHER_ID);
    TestBed.tick();
    expect(first.cancelled).toBe(true);
    http.expectOne(`/api/projects/${OTHER_ID}`).flush({ ...project, id: OTHER_ID, name: "Beta" });
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector("h1")?.textContent).toBe("Beta");
  });

  it("cancels its request when the page goes away", async () => {
    const fixture = await render(ID);
    const request = http.expectOne(`/api/projects/${ID}`);
    fixture.destroy();
    expect(request.cancelled).toBe(true);
  });
});
