import { flushPromises, mount } from "@vue/test-utils";
import axe from "axe-core";
import { afterEach, describe, expect, test, vi } from "vitest";
import { ApiError, type Project } from "../../src/api.ts";
import ProjectForm from "../../src/components/ProjectForm.vue";

const PROJECT: Project = { id: "0f4a7d52-8c1e-4b6a-9e3d-2a5b7c9d1e01", name: "Apollo", budgetMinor: 125050, createdAt: "2026-11-02T09:00:00.000Z" };

afterEach(() => {
  document.body.innerHTML = "";
});

function setup(submit: (input: { name: string; budgetMinor: number }) => Promise<Project>) {
  // Attached to the document so focus can be checked.
  return mount(ProjectForm, { props: { submit }, attachTo: document.body });
}

async function expectNoAxeViolations() {
  const results = await axe.run(document.body, { rules: { "color-contrast": { enabled: false }, region: { enabled: false } } });
  expect(results.violations.map((violation) => violation.id)).toEqual([]);
}

const field = (label: string) => {
  const element = [...document.querySelectorAll("label")].find((candidate) => candidate.textContent === label)!;
  return document.getElementById(element.htmlFor) as HTMLInputElement;
};

describe("ProjectForm", () => {
  test("checks the input before sending and focuses a summary that links to each field", async () => {
    const submit = vi.fn();
    const wrapper = setup(submit);
    await wrapper.find("input[name=budget]").setValue("12,50");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(submit).not.toHaveBeenCalled();
    const summary = wrapper.find(".error-summary");
    expect(summary.find("h2").text()).toBe("There are 2 problems");
    expect(document.activeElement).toBe(summary.element);
    expect(summary.attributes("aria-labelledby")).toBe(summary.find("h2").attributes("id"));
    const links = summary.findAll("a");
    expect(links.map((link) => link.attributes("href"))).toEqual([`#${field("Project name").id}`, `#${field("Budget in US dollars").id}`]);
    expect(field("Project name").getAttribute("aria-invalid")).toBe("true");
    expect(document.getElementById(field("Budget in US dollars").getAttribute("aria-describedby")!)!.textContent).toBe(
      "Enter an amount such as 1250 or 1250.50.",
    );
    expect(field("Budget in US dollars").value).toBe("12,50");
    await expectNoAxeViolations();
  });

  test("sends parsed input and emits the created project", async () => {
    const submit = vi.fn(async () => PROJECT);
    const wrapper = setup(submit);
    await wrapper.find("input[name=name]").setValue("  Apollo ");
    await wrapper.find("input[name=budget]").setValue("1250.5");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(submit).toHaveBeenCalledWith({ name: "Apollo", budgetMinor: 125050 });
    expect(wrapper.emitted("created")).toEqual([[PROJECT]]);
  });

  test("shows the server's field errors the same way", async () => {
    const wrapper = setup(async () => {
      throw new ApiError("http", "The server answered 422.", 422, { name: "A project with this name exists." });
    });
    await wrapper.find("input[name=name]").setValue("Apollo");
    await wrapper.find("input[name=budget]").setValue("5");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find(".error-summary h2").text()).toBe("There is a problem");
    expect(document.activeElement).toBe(wrapper.find(".error-summary").element);
    expect(field("Budget in US dollars").getAttribute("aria-invalid")).toBe("false");
  });

  test("a failure without field errors goes to the status message, and a fixed form clears old errors", async () => {
    const submit = vi.fn(async () => {
      throw new ApiError("network", "We could not reach the server. Check your connection and try again.");
    });
    const wrapper = setup(submit);
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find(".error-summary").exists()).toBe(true);
    await wrapper.find("input[name=name]").setValue("Apollo");
    await wrapper.find("input[name=budget]").setValue("5");
    await wrapper.find("form").trigger("submit");
    await flushPromises();
    expect(wrapper.find(".error-summary").exists()).toBe(false);
    expect(wrapper.find("[role=status]").text()).toBe("We could not reach the server. Check your connection and try again.");
  });

  test("disables the button while sending, and a second submit does nothing", async () => {
    let finish!: (project: Project) => void;
    const submit = vi.fn(() => new Promise<Project>((resolve) => (finish = resolve)));
    const wrapper = setup(submit);
    await wrapper.find("input[name=name]").setValue("Apollo");
    await wrapper.find("input[name=budget]").setValue("5");
    await wrapper.find("form").trigger("submit");
    const button = wrapper.find("button");
    expect(button.text()).toBe("Creating…");
    expect(button.attributes("disabled")).toBeDefined();
    await wrapper.find("form").trigger("submit");
    expect(submit).toHaveBeenCalledTimes(1);
    finish(PROJECT);
    await flushPromises();
    expect(wrapper.find("button").attributes("disabled")).toBeUndefined();
  });
});
