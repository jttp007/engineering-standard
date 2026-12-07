import { randomUUID } from "node:crypto";

import type { Identity } from "./auth.ts";
import type { CreateProject } from "./schemas.ts";

export interface Project {
  readonly id: string;
  readonly tenantId: string;
  readonly createdBy: string;
  readonly name: string;
  readonly budgetCents: number;
}

/** The public representation: internal fields never leave the service. */
export interface ProjectView {
  readonly id: string;
  readonly name: string;
  readonly budgetCents: number;
}

export function toView(project: Project): ProjectView {
  return { id: project.id, name: project.name, budgetCents: project.budgetCents };
}

export class StoreClosedError extends Error {
  override readonly name = "StoreClosedError";
}

export class CapacityError extends Error {
  override readonly name = "CapacityError";
}

/**
 * Stands in for a database pool: it is opened once per process, every lookup
 * is scoped by tenant, and it must be closed during shutdown.
 */
export class ProjectStore {
  readonly #projects = new Map<string, Project>();
  readonly #capacity: number;
  #closed = false;

  constructor(capacity = 10_000) {
    this.#capacity = capacity;
  }

  get closed(): boolean {
    return this.#closed;
  }

  create(identity: Identity, input: CreateProject): Project {
    this.#assertOpen();
    if (this.#projects.size >= this.#capacity) {
      throw new CapacityError("project store is full");
    }
    const project: Project = {
      id: randomUUID(),
      tenantId: identity.tenantId,
      createdBy: identity.userId,
      name: input.name,
      budgetCents: input.budgetCents,
    };
    this.#projects.set(project.id, project);
    return project;
  }

  /** Another tenant's project is reported exactly like a missing one. */
  findForTenant(tenantId: string, id: string): Project | undefined {
    this.#assertOpen();
    const project = this.#projects.get(id);
    return project?.tenantId === tenantId ? project : undefined;
  }

  close(): void {
    this.#closed = true;
  }

  #assertOpen(): void {
    if (this.#closed) {
      throw new StoreClosedError("project store is closed");
    }
  }
}
