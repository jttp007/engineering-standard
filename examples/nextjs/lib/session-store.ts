import { createHash, randomBytes } from "node:crypto";

// Opaque session IDs: the cookie holds 32 random bytes, the store keeps only their SHA-256,
// so a leaked store cannot be replayed and sign-out revokes the session at once.
export type Session = { userId: string; expiresAt: number };

export function createSessionStore(ttlMs: number) {
  const sessions = new Map<string, Session>();
  const digest = (token: string) => createHash("sha256").update(token).digest("hex");
  return {
    create(userId: string, now = Date.now()): { token: string; expiresAt: number } {
      const token = randomBytes(32).toString("base64url");
      const expiresAt = now + ttlMs;
      sessions.set(digest(token), { userId, expiresAt });
      return { token, expiresAt };
    },
    find(token: string | undefined, now = Date.now()): Session | null {
      if (token === undefined || !/^[A-Za-z0-9_-]{43}$/.test(token)) return null;
      const key = digest(token);
      const session = sessions.get(key);
      if (session === undefined) return null;
      if (session.expiresAt <= now) {
        sessions.delete(key);
        return null;
      }
      return session;
    },
    revoke(token: string | undefined): void {
      if (token !== undefined) sessions.delete(digest(token));
    },
  };
}
