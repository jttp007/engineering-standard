import type { QueryClient } from "@tanstack/react-query";

// Cached responses belong to the signed-in user. On sign-out, drop the whole cache before the
// session ends so the next user on this device cannot see them. clear() also aborts requests in
// flight (each removed query is cancelled), so a late answer cannot refill the cache.
export async function signOut(client: QueryClient, endSession: () => Promise<void>): Promise<void> {
  client.clear();
  await endSession();
}
