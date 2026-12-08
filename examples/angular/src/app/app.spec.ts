import { HttpTestingController } from "@angular/common/http/testing";
import { TestBed } from "@angular/core/testing";
import { Router } from "@angular/router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { App } from "./app";
import { testProviders } from "./testing";

describe("App", () => {
  beforeEach(() => TestBed.configureTestingModule({ providers: testProviders }));
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("sets titles, moves focus to main after client-side navigation but not on the first, and keeps the URL on skip", async () => {
    const fixture = TestBed.createComponent(App);
    document.body.appendChild(fixture.nativeElement);
    const router = TestBed.inject(Router);
    const http = TestBed.inject(HttpTestingController);
    const main: HTMLElement = fixture.nativeElement.querySelector("main");

    await router.navigateByUrl("/projects/new");
    await fixture.whenStable();
    expect(document.title).toBe("New project");
    expect(document.activeElement).not.toBe(main);

    await router.navigateByUrl("/nowhere");
    await fixture.whenStable();
    expect(document.title).toBe("Page not found");
    expect(document.activeElement).toBe(main);
    expect(main.querySelector("h1")?.textContent).toBe("Page not found");

    await router.navigateByUrl("/projects");
    TestBed.tick();
    http.expectOne("/api/projects").flush({ projects: [] });
    await fixture.whenStable();
    expect(document.title).toBe("Projects");

    (document.activeElement as HTMLElement | null)?.blur();
    fixture.nativeElement.querySelector(".skip-link").click();
    expect(document.activeElement).toBe(main);
    expect(router.url).toBe("/projects");
  });
});
