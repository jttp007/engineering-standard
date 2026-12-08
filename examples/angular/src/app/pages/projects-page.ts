import { Component } from "@angular/core";
import { RouterLink } from "@angular/router";
import { projectsResource, toApiError } from "../api";
import { formatBudget } from "../format";

@Component({
  selector: "app-projects-page",
  imports: [RouterLink],
  template: `
    <h1>Projects</h1>
    <p><a routerLink="/projects/new">New project</a></p>
    @if (projects.isLoading()) {
      <p role="status">Loading projects…</p>
    } @else if (projects.error(); as error) {
      <div role="alert">
        <p>{{ message(error) }}</p>
        <button type="button" (click)="projects.reload()">Try again</button>
      </div>
    } @else if (projects.hasValue()) {
      @if (projects.value().length === 0) {
        <p>No projects yet.</p>
      } @else {
        <ul>
          @for (project of projects.value(); track project.id) {
            <li><a [routerLink]="['/projects', project.id]">{{ project.name }}</a> – {{ budget(project.budgetMinor) }}</li>
          }
        </ul>
      }
    }
  `,
})
export class ProjectsPage {
  protected readonly projects = projectsResource();
  protected readonly budget = formatBudget;
  protected message(error: unknown): string {
    return toApiError(error).message;
  }
}
