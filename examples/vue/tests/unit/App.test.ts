import { flushPromises, mount } from "@vue/test-utils";
import { expect, test } from "vitest";
import { createMemoryHistory } from "vue-router";
import type { Api } from "../../src/api.ts";
import App from "../../src/App.vue";
import { API } from "../../src/injection.ts";
import { createAppRouter } from "../../src/router.ts";

const api: Api = {
  listProjects: async () => [],
  getProject: async () => null,
  createProject: async () => {
    throw new Error("not used");
  },
};

test("after a client-side navigation focus moves to main and the title changes, but not on the first load", async () => {
  const router = createAppRouter(createMemoryHistory());
  // Mount first, as the real app does, so the first navigation happens while App is listening.
  const wrapper = mount(App, { global: { plugins: [router], provide: { [API as symbol]: api } }, attachTo: document.body });
  await router.push("/projects/new");
  await flushPromises();
  expect(document.title).toBe("New project | Projects");
  expect(document.activeElement).toBe(document.body);
  await router.push("/");
  await flushPromises();
  expect(document.title).toBe("Your projects | Projects");
  expect(document.activeElement).toBe(wrapper.find("main").element);
  (document.activeElement as HTMLElement).blur();

  await router.push("/projects/new");
  await flushPromises();
  expect(document.title).toBe("New project | Projects");
  expect(document.activeElement).toBe(wrapper.find("main").element);
  expect(wrapper.find("h1").text()).toBe("New project");

  await router.push("/missing/page");
  await flushPromises();
  expect(wrapper.find("h1").text()).toBe("Page not found");
  expect(document.title).toBe("Page not found | Projects");
  wrapper.unmount();
});
