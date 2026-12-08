import { Component, input } from "@angular/core";
import { RouterLink } from "@angular/router";
import { isNotFound, projectResource, toApiError } from "../api";
import { formatBudget } from "../format";

@Component({
  selector: "app-project-page",
  imports: [RouterLink],
  template: `
    @if (project.isLoading()) {
      <p role="status">Loading project…</p>
    } @else if (project.error(); as error) {
      @if (notFound(error)) {
        <h1>Project not found</h1>
        <p><a routerLink="/projects">Back to projects</a></p>
      } @else {
        <h1>Project</h1>
        <div role="alert">
          <p>{{ message(error) }}</p>
          <button type="button" (click)="project.reload()">Try again</button>
        </div>
      }
    } @else if (project.hasValue()) {
      <h1>{{ project.value().name }}</h1>
      <p>Budget: {{ budget(project.value().budgetMinor) }}</p>
      @if (project.value().notesHtml; as notes) {
        <h2>Notes</h2>
        <!-- Angular's sanitizer cleans this binding; never bypass it for data from the API. -->
        <div class="notes" [innerHTML]="notes"></div>
      }
    }
  `,
})
export class ProjectPage {
  // Bound from the route parameter by withComponentInputBinding().
  readonly id = input.required<string>();
  protected readonly project = projectResource(() => this.id());
  protected readonly budget = formatBudget;
  protected readonly notFound = isNotFound;
  protected message(error: unknown): string {
    return toApiError(error).message;
  }
}
