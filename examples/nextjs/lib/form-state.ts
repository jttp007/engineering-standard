// The shape a Server Function returns to useActionState. Safe to import from client components.
import type { FieldErrors } from "./validation";

export type ProjectFormState = {
  errors: FieldErrors;
  message?: string;
  values: { name: string; budget: string };
};

export const INITIAL_PROJECT_FORM: ProjectFormState = { errors: {}, values: { name: "", budget: "" } };

export type SignInFormState = { error?: string; username: string };

export const INITIAL_SIGN_IN_FORM: SignInFormState = { username: "" };
