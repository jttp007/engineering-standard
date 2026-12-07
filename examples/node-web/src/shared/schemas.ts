import * as z from "zod";

/** Strict: unknown keys (mass assignment) and coerced values are rejected. */
export const createProjectSchema = z.strictObject({
  name: z.string().trim().min(1).max(100),
  budgetCents: z.int().min(0).max(1_000_000_000),
});
export type CreateProject = z.infer<typeof createProjectSchema>;

export const CURRENCIES = ["EUR", "GBP", "JPY"] as const;

export const budgetQuerySchema = z.strictObject({
  currency: z.enum(CURRENCIES),
});
export type BudgetQuery = z.infer<typeof budgetQuerySchema>;

export const projectIdSchema = z.uuid();

export const rateResponseSchema = z.object({
  rate: z.number().positive().max(1_000_000),
});
