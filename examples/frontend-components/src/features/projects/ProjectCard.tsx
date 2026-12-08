import { ExternalLink } from "../../ui";
import type { Project } from "./types";

// Presentational: renders from props only. No fetching, routing or global state.
export function ProjectCard({ project }: { project: Project }) {
  return (
    <article className="card" aria-labelledby={`project-${project.id}`}>
      <h3 className="card__title" id={`project-${project.id}`}>{project.name}</h3>
      <p className="muted">Owner: {project.owner}</p>
      <ExternalLink href={project.docsUrl}>Documentation</ExternalLink>
    </article>
  );
}
