import type { ReactNode } from 'react';
import type { Api, Project } from '../src/api';
import { ApiContext } from '../src/ApiContext';

export const PROJECT: Project = {
  id: '3f0c1a5e-8f8a-4c1e-9b7d-2a6f4e5d1c00',
  name: 'Apollo',
  budgetMinor: 125050,
  createdAt: '2026-12-09T10:00:00Z',
};

export function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

export function fakeApi(overrides: Partial<Api> = {}): Api {
  return {
    listProjects: jest.fn(async () => [PROJECT]),
    createProject: jest.fn(async () => PROJECT),
    ...overrides,
  };
}

export function withApi(api: Api) {
  return ({ children }: { children: ReactNode }) => <ApiContext.Provider value={api}>{children}</ApiContext.Provider>;
}
