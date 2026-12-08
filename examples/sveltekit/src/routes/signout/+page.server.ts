import { redirect } from "@sveltejs/kit";
import { signOut } from "#lib/server/auth.ts";
import type { Actions } from "./$types";

export const actions: Actions = {
  default: ({ cookies }) => {
    signOut(cookies);
    redirect(303, "/signin");
  },
};
