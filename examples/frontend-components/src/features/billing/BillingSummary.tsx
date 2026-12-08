import { ProjectCard, type Project } from "../projects";

// Uses another feature through its public entry, not its internal files.
export function BillingSummary({ project, monthlyCents }: { project: Project; monthlyCents: number }) {
  const amount = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(monthlyCents / 100);
  return (
    <section aria-labelledby="billing-heading">
      <h2 id="billing-heading">Billing</h2>
      <ProjectCard project={project} />
      <p>Monthly cost: {amount}</p>
    </section>
  );
}
