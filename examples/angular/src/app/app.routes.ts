import type { Routes } from "@angular/router";

// Route guards decide what to show, not what a user may do: the API checks every request.
export const routes: Routes = [
  { path: "", pathMatch: "full", redirectTo: "projects" },
  { path: "projects", title: "Projects", loadComponent: () => import("./pages/projects-page").then((m) => m.ProjectsPage) },
  { path: "projects/new", title: "New project", loadComponent: () => import("./pages/new-project-page").then((m) => m.NewProjectPage) },
  { path: "projects/:id", title: "Project", loadComponent: () => import("./pages/project-page").then((m) => m.ProjectPage) },
  { path: "**", title: "Page not found", loadComponent: () => import("./pages/not-found-page").then((m) => m.NotFoundPage) },
];
