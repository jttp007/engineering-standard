"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import type { ProjectFormState } from "../../lib/form-state";
import { currentUser } from "../../lib/server/auth";
import { createProject, RateLimitedError } from "../../lib/server/projects";
import { formFields, parseProject } from "../../lib/validation";

function text(value: FormDataEntryValue | null, max: number): string {
  return typeof value === "string" ? value.slice(0, max) : "";
}

export async function createProjectAction(_previous: ProjectFormState, formData: FormData): Promise<ProjectFormState> {
  if ((await currentUser()) === null) redirect("/signin?next=/projects");
  const values = { name: text(formData.get("name"), 200), budget: text(formData.get("budget"), 40) };

  const parsed = parseProject(formFields(formData));
  if (!parsed.ok) return { errors: parsed.errors, values };

  let id: string;
  try {
    // createProject checks the session again: the data layer does not trust its caller.
    id = (await createProject(parsed.data)).id;
  } catch (error) {
    if (error instanceof RateLimitedError) return { errors: {}, message: error.message, values };
    throw error;
  }
  revalidatePath("/projects");
  redirect(`/projects/${id}`);
}
