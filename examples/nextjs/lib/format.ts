// Minor units to display text, formatted on the server so the client needs no locale data.
const formatter = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });

export function formatBudget(budgetMinor: number): string {
  return formatter.format(budgetMinor / 100);
}
