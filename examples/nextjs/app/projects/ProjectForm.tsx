"use client";

import { useActionState, useEffect, useId, useRef } from "react";
import { INITIAL_PROJECT_FORM, type ProjectFormState } from "../../lib/form-state";

type Props = {
  action: (state: ProjectFormState, formData: FormData) => Promise<ProjectFormState>;
};

// Works without JavaScript (the form posts to the Server Function and the page re-renders with
// the returned state); with JavaScript, React submits it in a transition and keeps the page.
export function ProjectForm({ action }: Props) {
  const [state, formAction, pending] = useActionState(action, INITIAL_PROJECT_FORM);
  const summaryRef = useRef<HTMLDivElement>(null);
  const nameId = useId();
  const budgetId = useId();
  const summaryHeadingId = useId();
  const { errors } = state;
  // The form sends only these two fields, so only they can be wrong here.
  const errorCount = (errors.name === undefined ? 0 : 1) + (errors.budget === undefined ? 0 : 1);

  // Move focus to the summary after a failed submission so keyboard and screen reader users hear it.
  useEffect(() => {
    if (errorCount > 0) summaryRef.current?.focus();
  }, [state, errorCount]);

  return (
    <form action={formAction} noValidate aria-label="New project">
      {errorCount > 0 && (
        <div className="error-summary" ref={summaryRef} tabIndex={-1} aria-labelledby={summaryHeadingId}>
          <h2 id={summaryHeadingId}>There {errorCount === 1 ? "is a problem" : `are ${errorCount} problems`}</h2>
          <ul>
            {errors.name !== undefined && <li><a href={`#${nameId}`}>{errors.name}</a></li>}
            {errors.budget !== undefined && <li><a href={`#${budgetId}`}>{errors.budget}</a></li>}
          </ul>
        </div>
      )}
      <p role="status">{state.message ?? ""}</p>

      <label htmlFor={nameId}>Project name</label>
      {errors.name !== undefined && <p className="error" id={`${nameId}-error`}>{errors.name}</p>}
      <input
        id={nameId}
        name="name"
        defaultValue={state.values.name}
        aria-invalid={errors.name !== undefined}
        aria-describedby={errors.name !== undefined ? `${nameId}-error` : undefined}
      />

      <label htmlFor={budgetId}>Budget in US dollars</label>
      {errors.budget !== undefined && <p className="error" id={`${budgetId}-error`}>{errors.budget}</p>}
      <input
        id={budgetId}
        name="budget"
        inputMode="decimal"
        defaultValue={state.values.budget}
        aria-invalid={errors.budget !== undefined}
        aria-describedby={errors.budget !== undefined ? `${budgetId}-error` : undefined}
      />

      <div>
        <button type="submit" disabled={pending}>{pending ? "Creating…" : "Create project"}</button>
      </div>
    </form>
  );
}
