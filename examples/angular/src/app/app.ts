import { Component, DestroyRef, ElementRef, Injector, afterNextRender, inject, viewChild } from "@angular/core";
import { takeUntilDestroyed } from "@angular/core/rxjs-interop";
import { NavigationEnd, Router, RouterLink, RouterOutlet } from "@angular/router";
import { filter, skip } from "rxjs";

@Component({
  selector: "app-root",
  imports: [RouterOutlet, RouterLink],
  template: `
    <a class="skip-link" href="#main" (click)="skipToMain($event)">Skip to main content</a>
    <header>
      <nav aria-label="Main">
        <a routerLink="/projects">Projects</a>
        <a routerLink="/projects/new">New project</a>
      </nav>
    </header>
    <main id="main" tabindex="-1" #main>
      <router-outlet />
    </main>
  `,
})
export class App {
  private readonly main = viewChild.required<ElementRef<HTMLElement>>("main");
  private readonly injector = inject(Injector);

  constructor() {
    // The page title comes from each route's title (Angular's TitleStrategy). After a client-side
    // navigation focus moves to <main> so screen readers start at the new content; the first
    // navigation is the page load, which must leave focus at the top for the skip link.
    inject(Router)
      .events.pipe(
        filter((event) => event instanceof NavigationEnd),
        skip(1),
        takeUntilDestroyed(inject(DestroyRef)),
      )
      .subscribe(() => {
        afterNextRender({ write: () => this.main().nativeElement.focus() }, { injector: this.injector });
      });
  }

  // With <base href="/">, a bare "#main" link would navigate to "/#main" and lose the route.
  protected skipToMain(event: Event): void {
    event.preventDefault();
    this.main().nativeElement.focus();
  }
}
