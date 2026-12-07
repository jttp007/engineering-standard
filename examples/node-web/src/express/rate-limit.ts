import type { RequestHandler } from "express";

import { PROBLEM_CONTENT_TYPE, problem } from "../shared/problems.ts";

export interface RateLimitOptions {
  readonly limit: number;
  readonly windowMs: number;
  /** Bounds memory: the oldest client is forgotten when the table is full. */
  readonly maxClients?: number;
  readonly now?: () => number;
}

/**
 * A fixed-window limit per client address. The key is `req.ip`, so it is
 * only as trustworthy as the `trust proxy` setting. In production, enforce the
 * limit in a shared store or at the edge; this one is per process.
 */
export function rateLimitByIp(options: RateLimitOptions): RequestHandler {
  const { limit, windowMs, maxClients = 10_000, now = Date.now } = options;
  const windows = new Map<string, { count: number; resetAt: number }>();
  return (req, res, next) => {
    const key = req.ip ?? "unknown";
    const time = now();
    let window = windows.get(key);
    if (window === undefined || window.resetAt <= time) {
      windows.delete(key);
      if (windows.size >= maxClients) {
        const oldest = windows.keys().next();
        if (oldest.done !== true) {
          windows.delete(oldest.value);
        }
      }
      window = { count: 0, resetAt: time + windowMs };
      windows.set(key, window);
    }
    window.count += 1;
    if (window.count > limit) {
      res
        .status(429)
        .set("Retry-After", String(Math.ceil((window.resetAt - time) / 1000)))
        .type(PROBLEM_CONTENT_TYPE)
        .json(problem(429, { requestId: res.locals["requestId"] as string | undefined }));
      return;
    }
    next();
  };
}
