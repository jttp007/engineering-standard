import { createHash } from "node:crypto";

export interface Identity {
  readonly userId: string;
  readonly tenantId: string;
}

/**
 * API tokens keyed by the SHA-256 hex digest of the token. The service never
 * stores raw tokens, and a lookup by digest does not compare secret bytes.
 */
export type TokenTable = ReadonlyMap<string, Identity>;

export function hashToken(token: string): string {
  return createHash("sha256").update(token, "utf8").digest("hex");
}

// RFC 6750 token68 syntax, with a length bound so a huge header is not hashed.
const BEARER = /^Bearer ([A-Za-z0-9._~+/-]{20,512}=*)$/;

export function authenticate(
  header: string | undefined,
  tokens: TokenTable,
): Identity | undefined {
  if (header === undefined) {
    return undefined;
  }
  const token = BEARER.exec(header)?.[1];
  return token === undefined ? undefined : tokens.get(hashToken(token));
}
