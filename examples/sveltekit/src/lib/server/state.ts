import { createLimiter } from "../rate-limit.ts";
import { createSessionStore } from "../session-store.ts";

// Module state on the server is shared by every request and every user. Keep only process-wide
// data here (never "the current user"), and keep it on globalThis so a second copy of the module,
// in development or tests, shares it. One instance only: use a database and a shared cache for more.
export type ProjectRecord = { id: string; ownerId: string; name: string; budgetMinor: number; createdAt: string };

const SESSION_TTL_MS = 8 * 60 * 60 * 1000;

function createState() {
  return {
    sessions: createSessionStore(SESSION_TTL_MS),
    sessionTtlMs: SESSION_TTL_MS,
    signInFailures: createLimiter(5, 15 * 60 * 1000),
    projectCreates: createLimiter(20, 60 * 1000),
    projects: new Map<string, ProjectRecord>([
      ["0f4a7d52-8c1e-4b6a-9e3d-2a5b7c9d1e01", { id: "0f4a7d52-8c1e-4b6a-9e3d-2a5b7c9d1e01", ownerId: "alice", name: "Apollo", budgetMinor: 1_250_000, createdAt: "2026-11-02T09:00:00.000Z" }],
      ["7b2e9c14-3d6f-4a8b-b1c5-8e0f2a4d6c02", { id: "7b2e9c14-3d6f-4a8b-b1c5-8e0f2a4d6c02", ownerId: "bob", name: "Borealis", budgetMinor: 98_050, createdAt: "2026-11-03T10:30:00.000Z" }],
    ]),
  };
}

const KEY = Symbol.for("engineering-standard.sveltekit.state");
type State = ReturnType<typeof createState>;
const holder = globalThis as typeof globalThis & { [KEY]?: State };

export function state(): State {
  holder[KEY] ??= createState();
  return holder[KEY];
}
