"use client";

import { useActionState, useEffect, useRef } from "react";
import { INITIAL_SIGN_IN_FORM, type SignInFormState } from "../../lib/form-state";

type Props = {
  action: (state: SignInFormState, formData: FormData) => Promise<SignInFormState>;
  next: string;
};

export function SignInForm({ action, next }: Props) {
  const [state, formAction, pending] = useActionState(action, INITIAL_SIGN_IN_FORM);
  const alertRef = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (state.error !== undefined) alertRef.current?.focus();
  }, [state]);

  return (
    <form action={formAction}>
      {state.error !== undefined && (
        <p className="error" role="alert" tabIndex={-1} ref={alertRef}>{state.error}</p>
      )}
      <input type="hidden" name="next" value={next} />
      <label htmlFor="username">Username</label>
      <input id="username" name="username" autoComplete="username" required defaultValue={state.username} />
      <label htmlFor="password">Password</label>
      <input id="password" name="password" type="password" autoComplete="current-password" required />
      <div>
        <button type="submit" disabled={pending}>{pending ? "Signing in…" : "Sign in"}</button>
      </div>
    </form>
  );
}
