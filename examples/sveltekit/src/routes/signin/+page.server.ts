import { fail, redirect } from "@sveltejs/kit";
import { z } from "zod";
import { safeDestination } from "#lib/safe-redirect.ts";
import { signIn } from "#lib/server/auth.ts";
import type { Actions, PageServerLoad } from "./$types";

export const load: PageServerLoad = ({ locals, url }) => {
  const next = safeDestination(url.searchParams.get("next") ?? undefined);
  if (locals.user !== null) redirect(303, next);
  return { next };
};

const credentials = z.object({
  username: z.string().trim().min(1).max(64),
  password: z.string().min(1).max(200),
});

// A form action is a public POST endpoint: validate everything, trust nothing from the client.
export const actions: Actions = {
  default: async ({ request, cookies }) => {
    const form = await request.formData();
    const rawUsername = form.get("username");
    const username = typeof rawUsername === "string" ? rawUsername.slice(0, 64) : "";
    const parsed = credentials.safeParse({ username: rawUsername, password: form.get("password") });
    if (!parsed.success) return fail(400, { error: "Enter your username and password.", username });

    const outcome = signIn(cookies, parsed.data.username, parsed.data.password);
    if (outcome === "locked") return fail(429, { error: "Too many attempts. Wait 15 minutes, then try again.", username });
    // One message for an unknown user and a wrong password, so the form does not reveal which names exist.
    if (outcome === "invalid") return fail(400, { error: "The username or password is not correct.", username });
    redirect(303, safeDestination(form.get("next")));
  },
};
