import type { LogEntry } from "./http.ts";

/** One JSON object per line on stdout, for the platform's log collector. */
export function jsonLog(entry: LogEntry): void {
  process.stdout.write(`${JSON.stringify({ time: new Date().toISOString(), ...entry })}\n`);
}
