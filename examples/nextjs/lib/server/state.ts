import "server-only";
import { createLimiter } from "../rate-limit";
import { createSessionStore } from "../session-store";

// Next.js may load a module more than once (proxy, instrumentation and route bundles are separate),
// so process-wide state hangs off globalThis under a private symbol. One instance only: use a
// database and a shared cache when you run more than one.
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

const KEY = Symbol.for("engineering-standard.nextjs.state");
type State = ReturnType<typeof createState>;
const holder = globalThis as typeof globalThis & { [KEY]?: State };

export function state(): State {
  holder[KEY] ??= createState();
  return holder[KEY];
}
