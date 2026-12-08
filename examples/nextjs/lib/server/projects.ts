import "server-only";
import { randomUUID } from "node:crypto";
import type { ProjectInput } from "../validation";
import { requireUser } from "./auth";
import { state, type ProjectRecord } from "./state";

// The data access layer: every read and write checks the session itself, so a page, route
// handler or Server Function that forgets a check still cannot reach another user's data.
// It returns data transfer objects with only the fields the UI needs (no owner ID).
export type ProjectDto = { id: string; name: string; budgetMinor: number; createdAt: string };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

function toDto(record: ProjectRecord): ProjectDto {
  return { id: record.id, name: record.name, budgetMinor: record.budgetMinor, createdAt: record.createdAt };
}

export async function listProjects(): Promise<ProjectDto[]> {
  const user = await requireUser();
  return [...state().projects.values()]
    .filter((project) => project.ownerId === user.id)
    .sort((a, b) => a.createdAt.localeCompare(b.createdAt))
    .map(toDto);
}

// Another user's project and a missing one look the same: null, which the caller turns into 404.
export async function findProject(id: string): Promise<ProjectDto | null> {
  const user = await requireUser();
  if (!UUID.test(id)) return null;
  const project = state().projects.get(id);
  return project !== undefined && project.ownerId === user.id ? toDto(project) : null;
}

export class RateLimitedError extends Error {
  constructor() {
    super("Too many projects created; try again in a minute");
  }
}

export async function createProject(input: ProjectInput): Promise<ProjectDto> {
  const user = await requireUser();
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
