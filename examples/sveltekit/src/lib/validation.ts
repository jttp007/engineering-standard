// Framework-free input rules, shared by the Server Function and the route handler.
import { z } from "zod";

export const NAME_MAX = 80;
export const BUDGET_MAX_MINOR = 100_000_000; // 1,000,000.00

const projectSchema = z.object({
  name: z
    .string({ error: "Enter a project name." })
    .trim()
    .min(1, { error: "Enter a project name." })
    .max(NAME_MAX, { error: `Use ${NAME_MAX} characters or fewer.` }),
  budget: z
    .string({ error: "Enter a budget." })
    .trim()
    .min(1, { error: "Enter a budget." })
    .regex(/^\d{1,7}(\.\d{1,2})?$/, { error: "Enter an amount such as 1250 or 1250.50." }),
});

export type ProjectInput = { name: string; budgetMinor: number };
// "form" is for problems that belong to no single field, such as unknown fields in a JSON body.
export type FieldErrors = Partial<Record<"name" | "budget" | "form", string>>;
export type ParseResult = { ok: true; data: ProjectInput } | { ok: false; errors: FieldErrors };

// Decimal text to minor units without floating point: "12.5" becomes 1250.
export function toMinorUnits(text: string): number {
  const [whole, fraction = ""] = text.split(".");
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
}

// Accepts plain objects only: a route handler passes parsed JSON, a Server Function passes form fields.
export function parseProject(input: unknown): ParseResult {
  if (typeof input !== "object" || input === null || Array.isArray(input)) {
    return { ok: false, errors: { name: "Enter a project name.", budget: "Enter a budget." } };
  }
  const result = projectSchema.strict().safeParse(input);
  if (!result.success) {
    const errors: FieldErrors = {};
    for (const issue of result.error.issues) {
      const field = issue.path[0];
      if (issue.code === "unrecognized_keys") {
        errors.form = `Remove unknown fields: ${issue.keys.join(", ")}.`;
      } else if ((field === "name" || field === "budget") && errors[field] === undefined) {
        errors[field] = issue.message;
      }
    }
    return { ok: false, errors };
  }
  const budgetMinor = toMinorUnits(result.data.budget);
  if (budgetMinor <= 0 || budgetMinor > BUDGET_MAX_MINOR) {
    return { ok: false, errors: { budget: "Enter an amount from 0.01 to 1,000,000.00." } };
  }
  return { ok: true, data: { name: result.data.name, budgetMinor } };
}

// Form fields arrive as FormData; read only the two the form sends, so extra fields are ignored.
export function formFields(formData: FormData): Record<string, unknown> {
  return { name: formData.get("name") ?? undefined, budget: formData.get("budget") ?? undefined };
}
