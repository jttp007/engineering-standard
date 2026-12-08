import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { safeDestination } from "../../lib/safe-redirect";
import { currentUser } from "../../lib/server/auth";
import { signInAction } from "./actions";
import { SignInForm } from "./SignInForm";

export const metadata: Metadata = { title: "Sign in" };

export default async function SignInPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const next = safeDestination((await searchParams).next);
  if ((await currentUser()) !== null) redirect(next);
  return (
    <>
      <h1>Sign in</h1>
      <SignInForm action={signInAction} next={next} />
    </>
  );
}
