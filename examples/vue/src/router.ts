import { createRouter, createWebHistory, type RouterHistory } from "vue-router";
import NewProjectPage from "./pages/NewProjectPage.vue";
import NotFoundPage from "./pages/NotFoundPage.vue";
import ProjectPage from "./pages/ProjectPage.vue";
import ProjectsPage from "./pages/ProjectsPage.vue";

// Route guards and hidden links are for the user's convenience. They are not security: the
// browser runs this code, so the API must check every request itself.
export function createAppRouter(history: RouterHistory = createWebHistory()) {
  const router = createRouter({
    history,
    routes: [
      { path: "/", component: ProjectsPage, meta: { title: "Your projects" } },
      { path: "/projects/new", component: NewProjectPage, meta: { title: "New project" } },
      { path: "/projects/:id", component: ProjectPage, props: true, meta: { title: "Project" } },
      { path: "/:path(.*)*", component: NotFoundPage, meta: { title: "Page not found" } },
    ],
  });
  router.afterEach((to) => {
    document.title = `${String(to.meta.title ?? "Projects")} | Projects`;
  });
  return router;
}
