const formatter = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });

export function formatBudget(budgetMinor: number): string {
  return formatter.format(budgetMinor / 100);
}
