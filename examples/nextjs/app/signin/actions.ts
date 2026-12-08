"use server";

import { redirect } from "next/navigation";
import { z } from "zod";
import type { SignInFormState } from "../../lib/form-state";
import { safeDestination } from "../../lib/safe-redirect";
import { signIn, signOut } from "../../lib/server/auth";

const credentials = z.object({
  username: z.string().trim().min(1).max(64),
  password: z.string().min(1).max(200),
});

// A Server Function is a public POST endpoint: validate everything, trust nothing from the client.
export async function signInAction(_previous: SignInFormState, formData: FormData): Promise<SignInFormState> {
  const parsed = credentials.safeParse({ username: formData.get("username"), password: formData.get("password") });
  const username = typeof formData.get("username") === "string" ? String(formData.get("username")).slice(0, 64) : "";
  if (!parsed.success) return { error: "Enter your username and password.", username };

  const outcome = await signIn(parsed.data.username, parsed.data.password);
  if (outcome === "locked") return { error: "Too many attempts. Wait 15 minutes, then try again.", username };
  // One message for an unknown user and a wrong password, so the form does not reveal which names exist.
  if (outcome === "invalid") return { error: "The username or password is not correct.", username };
  redirect(safeDestination(formData.get("next")));
}

export async function signOutAction(): Promise<void> {
  await signOut();
  redirect("/signin");
}
