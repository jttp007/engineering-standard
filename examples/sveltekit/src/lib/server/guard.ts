import { redirect } from "@sveltejs/kit";
import { UnauthenticatedError } from "./auth.ts";

// Pages answer a missing session with a redirect to sign-in; endpoints answer 401 instead.
export function orSignIn<T>(next: string, run: () => T): T {
  try {
    return run();
  } catch (error) {
    if (error instanceof UnauthenticatedError) redirect(303, `/signin?next=${encodeURIComponent(next)}`);
    throw error;
  }
}
