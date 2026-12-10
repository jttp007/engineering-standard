// The same input rules as the web examples (examples/vue/src/validation.ts), so a form on the phone
// and the server agree. The server still checks every request: this copy is for fast feedback.
import { z } from 'zod';

export const NAME_MAX = 80;
export const BUDGET_MAX_MINOR = 100_000_000; // 1,000,000.00

const projectSchema = z.strictObject({
  name: z
    .string({ error: 'Enter a project name.' })
    .trim()
    .min(1, { error: 'Enter a project name.' })
    .max(NAME_MAX, { error: `Use ${NAME_MAX} characters or fewer.` }),
  budget: z
    .string({ error: 'Enter a budget.' })
    .trim()
    .min(1, { error: 'Enter a budget.' })
    .regex(/^\d{1,7}(\.\d{1,2})?$/, { error: 'Enter an amount such as 1250 or 1250.50.' }),
});

export type ProjectInput = { name: string; budgetMinor: number };
export type Field = 'name' | 'budget';
export type FieldErrors = Partial<Record<Field, string>>;
export type ParseResult = { ok: true; data: ProjectInput } | { ok: false; errors: FieldErrors };

// Decimal text to minor units without floating point: "12.5" becomes 1250.
export function toMinorUnits(text: string): number {
  const [whole = '0', fraction = ''] = text.split('.');
  return Number(whole) * 100 + Number(fraction.padEnd(2, '0'));
}

export function parseProject(input: { name: string; budget: string }): ParseResult {
  const result = projectSchema.safeParse(input);
  if (!result.success) {
    const errors: FieldErrors = {};
    for (const issue of result.error.issues) {
      const field = issue.path[0];
      if ((field === 'name' || field === 'budget') && errors[field] === undefined) {
        errors[field] = issue.message;
      }
    }
    return { ok: false, errors };
  }
  const budgetMinor = toMinorUnits(result.data.budget);
  if (budgetMinor <= 0 || budgetMinor > BUDGET_MAX_MINOR) {
    return { ok: false, errors: { budget: 'Enter an amount from 0.01 to 1,000,000.00.' } };
  }
  return { ok: true, data: { name: result.data.name, budgetMinor } };
}

export function formatMinor(minor: number): string {
  return `$${(minor / 100).toFixed(2)}`;
}
