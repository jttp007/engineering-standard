import { Component, ElementRef, Injector, afterNextRender, computed, inject, signal, viewChild } from "@angular/core";
import { type FieldTree, FormField, form, submit, validate } from "@angular/forms/signals";
import { Router } from "@angular/router";
import { ProjectsApi, toApiError } from "../api";
import { budgetError, nameError } from "../form-rules";
import { parseProject } from "../validation";

type Model = { name: string; budget: string };
type SummaryItem = { id: string; message: string };

@Component({
  selector: "app-new-project-page",
  imports: [FormField],
  template: `
    <h1>New project</h1>
    @if (summary().length > 0) {
      <div #summaryBox class="error-summary" role="alert" tabindex="-1" aria-labelledby="error-summary-title">
        <h2 id="error-summary-title">There is a problem</h2>
        <ul>
          @for (item of summary(); track item.id) {
            <li><a [href]="'#' + item.id" (click)="focusField($event, item.id)">{{ item.message }}</a></li>
          }
        </ul>
      </div>
    }
    @if (status()) {
      <p class="error" role="status">{{ status() }}</p>
    }
    <form (submit)="save($event)" novalidate>
      <label for="project-name">Name</label>
      <input
        id="project-name"
        autocomplete="off"
        [formField]="projectForm.name"
        [attr.aria-invalid]="shown(projectForm.name) ? 'true' : null"
        [attr.aria-describedby]="shown(projectForm.name) ? 'project-name-error' : null"
      />
      @if (shown(projectForm.name)) {
        <p id="project-name-error" class="error">{{ firstError(projectForm.name) }}</p>
      }
      <label for="project-budget">Budget (USD)</label>
      <input
        id="project-budget"
        inputmode="decimal"
        autocomplete="off"
        [formField]="projectForm.budget"
        [attr.aria-invalid]="shown(projectForm.budget) ? 'true' : null"
        [attr.aria-describedby]="shown(projectForm.budget) ? 'project-budget-error' : null"
      />
      @if (shown(projectForm.budget)) {
        <p id="project-budget-error" class="error">{{ firstError(projectForm.budget) }}</p>
      }
      <button type="submit" [disabled]="projectForm().submitting()">
        {{ projectForm().submitting() ? "Saving…" : "Create project" }}
      </button>
    </form>
  `,
})
export class NewProjectPage {
  private readonly api = inject(ProjectsApi);
  private readonly router = inject(Router);
  private readonly injector = inject(Injector);
  private readonly summaryBox = viewChild<ElementRef<HTMLElement>>("summaryBox");

  protected readonly model = signal<Model>({ name: "", budget: "" });
  protected readonly projectForm = form(this.model, (path) => {
    validate(path.name, ({ value }) => {
      const message = nameError(value());
      return message === undefined ? null : { kind: "rule", message };
    });
    validate(path.budget, ({ value }) => {
      const message = budgetError(value());
      return message === undefined ? null : { kind: "rule", message };
    });
  });
  protected readonly status = signal("");
  private readonly attempted = signal(false);

  // The summary lists the same messages as the fields, after the first submission attempt.
  protected readonly summary = computed<SummaryItem[]>(() => {
    if (!this.attempted()) return [];
    const items: SummaryItem[] = [];
    const name = this.firstError(this.projectForm.name);
    const budget = this.firstError(this.projectForm.budget);
    if (name !== undefined) items.push({ id: "project-name", message: name });
    if (budget !== undefined) items.push({ id: "project-budget", message: budget });
    return items;
  });

  protected shown(field: FieldTree<string>): boolean {
    return field().touched() && field().errors().length > 0;
  }

  protected firstError(field: FieldTree<string>): string | undefined {
    return field().errors()[0]?.message;
  }

  protected async save(event: Event): Promise<void> {
    event.preventDefault();
    this.status.set("");
    this.attempted.set(true);
    const ok = await submit(this.projectForm, {
      action: async (fields) => {
        const parsed = parseProject(this.model());
        if (!parsed.ok) return { kind: "rule", message: "Check the form." };
        try {
          const project = await this.api.create(parsed.data);
          await this.router.navigate(["/projects", project.id]);
          return undefined;
        } catch (error) {
          const failure = toApiError(error);
          const errors = [];
          if (failure.fieldErrors.name !== undefined) errors.push({ kind: "server", message: failure.fieldErrors.name, fieldTree: fields.name });
          if (failure.fieldErrors.budget !== undefined) errors.push({ kind: "server", message: failure.fieldErrors.budget, fieldTree: fields.budget });
          if (errors.length === 0) this.status.set(failure.message);
          return errors;
        }
      },
    });
    if (!ok && this.summary().length > 0) {
      afterNextRender({ write: () => this.summaryBox()?.nativeElement.focus() }, { injector: this.injector });
    }
  }

  // With <base href="/">, "#project-name" would navigate to "/#project-name"; focus the field instead.
  protected focusField(event: Event, id: string): void {
    event.preventDefault();
    document.getElementById(id)?.focus();
  }
}
