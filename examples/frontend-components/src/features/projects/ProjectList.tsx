import { useEffect, useState } from "react";
import { Button } from "../../ui";
import { ProjectCard } from "./ProjectCard";
import type { Project } from "./types";

type State =
  | { kind: "loading" }
  | { kind: "error" }
  | { kind: "ready"; projects: Project[] };

// Container: owns loading and its states, and passes data down. The loader is injected so the
// component can be tested and reused without a network.
export function ProjectList({ load }: { load: (signal: AbortSignal) => Promise<Project[]> }) {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setState({ kind: "loading" });
    load(controller.signal).then(
      (projects) => setState({ kind: "ready", projects }),
      () => {
        if (!controller.signal.aborted) setState({ kind: "error" });
      },
    );
    return () => controller.abort();
  }, [load, attempt]);

  if (state.kind === "loading") return <p role="status">Loading projects…</p>;
  if (state.kind === "error") {
    return (
      <div role="alert">
        <p>Projects could not be loaded.</p>
        <Button variant="secondary" onClick={() => setAttempt((n) => n + 1)}>Try again</Button>
      </div>
    );
  }
  if (state.projects.length === 0) return <p>No projects yet.</p>;
  return (
    <ul className="project-list">
      {state.projects.map((project) => (
        <li key={project.id}><ProjectCard project={project} /></li>
      ))}
    </ul>
  );
}
