// A fixed-window counter. In-memory state fits one instance; use a shared store (Redis) when you run several.
export type Limiter = { hit(key: string, now?: number): boolean; reset(key: string): void };

export function createLimiter(limit: number, windowMs: number): Limiter {
  const windows = new Map<string, { start: number; count: number }>();
  return {
    // Returns true while the key is within its limit, false once it is over.
    hit(key, now = Date.now()) {
      const current = windows.get(key);
      if (current === undefined || now - current.start >= windowMs) {
        windows.set(key, { start: now, count: 1 });
        return true;
      }
      current.count += 1;
      return current.count <= limit;
    },
    reset(key) {
      windows.delete(key);
    },
  };
}
