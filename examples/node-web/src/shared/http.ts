import { randomUUID } from "node:crypto";
import type { IncomingMessage, ServerResponse } from "node:http";

/**
 * An AbortSignal that fires when the client goes away before the response is
 * finished, so outbound calls made for that client stop too.
 */
export function clientGoneSignal(response: ServerResponse): AbortSignal {
  const controller = new AbortController();
  response.once("close", () => {
    if (!response.writableFinished) {
      controller.abort(new Error("client closed the connection"));
    }
  });
  return controller.signal;
}

const SAFE_REQUEST_ID = /^[A-Za-z0-9._-]{1,64}$/;

/** Reuses a caller's request ID only if it is short and harmless in logs. */
export function requestIdFor(request: IncomingMessage): string {
  const inbound = request.headers["x-request-id"];
  return typeof inbound === "string" && SAFE_REQUEST_ID.test(inbound) ? inbound : randomUUID();
}

export type LogEntry = Readonly<Record<string, unknown>>;
export type Logger = (entry: LogEntry) => void;

export function errorFields(error: unknown): LogEntry {
  return error instanceof Error
    ? { errorName: error.name, errorMessage: error.message, stack: error.stack }
    : { errorName: typeof error };
}
