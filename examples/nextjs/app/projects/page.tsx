import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { formatBudget } from "../../lib/format";
import { currentUser } from "../../lib/server/auth";
import { listProjects } from "../../lib/server/projects";
import { createProjectAction } from "./actions";
import { ProjectForm } from "./ProjectForm";

export const metadata: Metadata = { title: "Your projects" };

// No loading.tsx here on purpose: a segment-level loading boundary starts streaming with status
// 200 before this component runs, so redirect() would arrive as a <meta refresh> and notFound()
// in /projects/[id] as a 200. Check access first, then stream only the slow part.
export default async function ProjectsPage() {
  if ((await currentUser()) === null) redirect("/signin?next=/projects");
  return (
    <>
      <h1>Your projects</h1>
      <Suspense fallback={<p role="status">Loading projects…</p>}>
        <ProjectList />
      </Suspense>
      <h2>New project</h2>
      <ProjectForm action={createProjectAction} />
    </>
  );
}

async function ProjectList() {
  const projects = await listProjects();
  if (projects.length === 0) return <p>You have no projects yet. Create one below.</p>;
  return (
    <ul aria-label="Projects">
      {projects.map((project) => (
        <li key={project.id}>
          <Link href={`/projects/${project.id}`}>{project.name}</Link> ({formatBudget(project.budgetMinor)})
        </li>
      ))}
    </ul>
  );
}
