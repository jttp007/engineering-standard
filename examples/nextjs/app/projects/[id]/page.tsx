import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { formatBudget } from "../../../lib/format";
import { currentUser } from "../../../lib/server/auth";
import { findProject } from "../../../lib/server/projects";

export const metadata: Metadata = { title: "Project" };

export default async function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if ((await currentUser()) === null) redirect(`/signin?next=/projects/${encodeURIComponent(id)}`);
  const project = await findProject(id);
  if (project === null) notFound();
  return (
    <>
      <h1>{project.name}</h1>
      <dl>
        <dt>Budget</dt>
        <dd>{formatBudget(project.budgetMinor)}</dd>
        <dt>Created</dt>
        <dd><time dateTime={project.createdAt}>{project.createdAt.slice(0, 10)}</time></dd>
      </dl>
      <p><Link href="/projects">All projects</Link></p>
    </>
  );
}
