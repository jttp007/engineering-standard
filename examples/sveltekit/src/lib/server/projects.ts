import { randomUUID } from "node:crypto";
import type { ProjectInput } from "../validation.ts";
import { requireUser } from "./auth.ts";
import { state, type ProjectRecord } from "./state.ts";

// The data access layer: every read and write checks the session itself, so a load function,
// form action or endpoint that forgets a check still cannot reach another user's data.
// It returns data transfer objects with only the fields the UI needs (no owner ID).
export type ProjectDto = { id: string; name: string; budgetMinor: number; createdAt: string };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

function toDto(record: ProjectRecord): ProjectDto {
  return { id: record.id, name: record.name, budgetMinor: record.budgetMinor, createdAt: record.createdAt };
}

export function listProjects(): ProjectDto[] {
  const user = requireUser();
  return [...state().projects.values()]
    .filter((project) => project.ownerId === user.id)
    .sort((a, b) => a.createdAt.localeCompare(b.createdAt))
    .map(toDto);
}

// Another user's project and a missing one look the same: null, which the caller turns into 404.
export function findProject(id: string): ProjectDto | null {
  const user = requireUser();
  if (!UUID.test(id)) return null;
  const project = state().projects.get(id);
  return project !== undefined && project.ownerId === user.id ? toDto(project) : null;
}

export class RateLimitedError extends Error {
  constructor() {
    super("Too many projects created; try again in a minute");
  }
}

export function createProject(input: ProjectInput): ProjectDto {
  const user = requireUser();
  if (!state().projectCreates.hit(user.id)) throw new RateLimitedError();
  const record: ProjectRecord = {
    id: randomUUID(),
    ownerId: user.id,
    name: input.name,
    budgetMinor: input.budgetMinor,
    createdAt: new Date().toISOString(),
  };
  state().projects.set(record.id, record);
  return toDto(record);
}
