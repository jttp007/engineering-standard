// A page that renders every design-system component in its states, for the browser tests.
// ?theme=dark or ?theme=contrast sets data-theme; without it the user's preferences decide.
import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { BillingSummary } from "./features/billing";
import { ProjectList, type Project } from "./features/projects";
import { Button, Dialog, ExternalLink, Tabs, TextField } from "./ui";

const theme = new URLSearchParams(location.search).get("theme");
if (theme === "dark" || theme === "contrast" || theme === "light") document.documentElement.dataset.theme = theme;

const projects: Project[] = [
  { id: "atlas", name: "Atlas", owner: "Platform team", docsUrl: "https://example.com/atlas" },
  { id: "beacon", name: "Beacon", owner: "Payments team", docsUrl: "javascript:alert(1)" },
];
const load = () => Promise.resolve(projects);

function Gallery() {
  const [open, setOpen] = useState(false);
  const [result, setResult] = useState("");
  return (
    <main className="gallery">
      <h1>Component gallery</h1>

      <section aria-labelledby="buttons">
        <h2 id="buttons">Buttons</h2>
        <Button>Save</Button> <Button variant="secondary">Cancel</Button> <Button variant="danger">Delete</Button>{" "}
        <Button disabled>Saving…</Button>
      </section>

      <section aria-labelledby="fields">
        <h2 id="fields">Text fields</h2>
        <TextField label="Project name" hint="Shown to everyone in the workspace." name="name" />
        <TextField label="Budget" error="Enter an amount in dollars, like 1200." defaultValue="twelve" name="budget" />
      </section>

      <section aria-labelledby="tabs">
        <h2 id="tabs">Tabs</h2>
        <Tabs defaultValue="overview">
          <Tabs.List label="Project details">
            <Tabs.Tab value="overview">Overview</Tabs.Tab>
            <Tabs.Tab value="members">Members</Tabs.Tab>
            <Tabs.Tab value="archive" disabled>Archive</Tabs.Tab>
            <Tabs.Tab value="settings">Settings</Tabs.Tab>
          </Tabs.List>
          <Tabs.Panel value="overview"><p>Overview content.</p></Tabs.Panel>
          <Tabs.Panel value="members"><p>Members content.</p></Tabs.Panel>
          <Tabs.Panel value="archive"><p>Archive content.</p></Tabs.Panel>
          <Tabs.Panel value="settings"><p>Settings content.</p></Tabs.Panel>
        </Tabs>
      </section>

      <section aria-labelledby="dialogs">
        <h2 id="dialogs">Dialog</h2>
        <Button variant="danger" onClick={() => setOpen(true)}>Delete project</Button>
        <p role="status">{result}</p>
        <Dialog
          open={open}
          title="Delete Atlas?"
          onClose={() => setOpen(false)}
          actions={
            <>
              <Button variant="secondary" type="submit" value="cancel" onClick={() => setResult("Kept.")}>Cancel</Button>
              <Button variant="danger" type="submit" value="confirm" onClick={() => setResult("Deleted.")}>Delete</Button>
            </>
          }
        >
          <p>This removes the project and its history.</p>
        </Dialog>
      </section>

      <section aria-labelledby="links">
        <h2 id="links">Links</h2>
        <p><ExternalLink href="https://example.com/handbook">Handbook</ExternalLink></p>
      </section>

      <section aria-labelledby="projects">
        <h2 id="projects">Projects</h2>
        <ProjectList load={load} />
      </section>

      <BillingSummary project={projects[0]!} monthlyCents={129900} />
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Gallery />
  </StrictMode>,
);
