import { error } from "@sveltejs/kit";
import { formatBudget } from "#lib/format.ts";
import { orSignIn } from "#lib/server/guard.ts";
import { findProject } from "#lib/server/projects.ts";
import type { PageServerLoad } from "./$types";

export const load: PageServerLoad = ({ params }) =>
  orSignIn(`/projects/${params.id}`, () => {
    const project = findProject(params.id);
    // Another user's project and a missing one get the same 404.
    if (project === null) error(404, "Not found");
    return { project: { name: project.name, budget: formatBudget(project.budgetMinor), createdAt: project.createdAt } };
  });
