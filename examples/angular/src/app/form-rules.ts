// Per-field messages from the shared rules, so each field shows its own error even when the
// other field is empty. The server applies the same rules and its answer is final.
import { parseProject } from "./validation";

export function nameError(name: string): string | undefined {
  const result = parseProject({ name, budget: "1" });
  return result.ok ? undefined : result.errors.name;
}

export function budgetError(budget: string): string | undefined {
  const result = parseProject({ name: "x", budget });
  return result.ok ? undefined : result.errors.budget;
}
