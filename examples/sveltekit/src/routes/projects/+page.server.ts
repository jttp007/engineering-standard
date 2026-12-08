import { fail, redirect } from "@sveltejs/kit";
import { formatBudget } from "#lib/format.ts";
import { orSignIn } from "#lib/server/guard.ts";
import { createProject, listProjects, RateLimitedError } from "#lib/server/projects.ts";
import { formFields, parseProject } from "#lib/validation.ts";
import type { Actions, PageServerLoad } from "./$types";

export const load: PageServerLoad = () =>
  orSignIn("/projects", () => ({
    // Only the fields the page shows; this object is serialized into the page.
    projects: listProjects().map((project) => ({ id: project.id, name: project.name, budget: formatBudget(project.budgetMinor) })),
  }));

function text(value: FormDataEntryValue | null, max: number): string {
  return typeof value === "string" ? value.slice(0, max) : "";
}

export const actions: Actions = {
  default: async ({ request }) => {
    const form = await request.formData();
    const values = { name: text(form.get("name"), 200), budget: text(form.get("budget"), 40) };
    const parsed = parseProject(formFields(form));
    // The data layer checks the session; orSignIn turns a missing one into a redirect.
    return orSignIn("/projects", () => {
      if (!parsed.ok) {
        listProjects(); // check the session before answering with validation errors
        return fail(422, { errors: parsed.errors, values, message: "" });
      }
      let id: string;
      try {
        id = createProject(parsed.data).id;
      } catch (error) {
        if (error instanceof RateLimitedError) return fail(429, { errors: {}, values, message: error.message });
        throw error;
      }
      redirect(303, `/projects/${id}`);
    });
  },
};
