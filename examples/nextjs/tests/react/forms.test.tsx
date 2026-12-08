import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { describe, expect, test, vi } from "vitest";
import { ProjectForm } from "../../app/projects/ProjectForm";
import { SignInForm } from "../../app/signin/SignInForm";
import type { ProjectFormState, SignInFormState } from "../../lib/form-state";

async function expectNoAxeViolations(container: HTMLElement) {
  // jsdom cannot compute colours, so contrast is checked in the browser tests instead.
  const results = await axe.run(container, { rules: { "color-contrast": { enabled: false } } });
  expect(results.violations.map((violation) => violation.id)).toEqual([]);
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

describe("ProjectForm", () => {
  test("starts with labelled, valid fields and no error summary", async () => {
    const { container } = render(<ProjectForm action={vi.fn()} />);
    expect(screen.getByRole("textbox", { name: "Project name" })).toHaveAttribute("aria-invalid", "false");
    expect(screen.getByRole("textbox", { name: "Budget in US dollars" })).toHaveAttribute("inputmode", "decimal");
    expect(screen.queryByRole("heading", { name: /problem/ })).toBeNull();
    await expectNoAxeViolations(container);
  });

  test("sends the typed values to the action as form data", async () => {
    const action = vi.fn(async (state: ProjectFormState, _formData: FormData) => state);
    render(<ProjectForm action={action} />);
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: "Project name" }), "Apollo");
    await user.type(screen.getByRole("textbox", { name: "Budget in US dollars" }), "1250.50");
    await user.click(screen.getByRole("button", { name: "Create project" }));
    expect(action).toHaveBeenCalledTimes(1);
    const formData = action.mock.calls[0]![1];
    expect(Object.fromEntries(formData)).toEqual({ name: "Apollo", budget: "1250.50" });
  });

  test("after a failed submission, focuses a summary that links to each invalid field", async () => {
    const action = vi.fn(async (): Promise<ProjectFormState> => ({
      errors: { name: "Enter a project name.", budget: "Enter an amount such as 1250 or 1250.50." },
      values: { name: "", budget: "12,50" },
    }));
    const { container } = render(<ProjectForm action={action} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Create project" }));

    const heading = await screen.findByRole("heading", { name: "There are 2 problems" });
    const summary = heading.parentElement!;
    expect(summary).toHaveFocus();
    expect(summary).toHaveAttribute("aria-labelledby", heading.id);

    const name = screen.getByRole("textbox", { name: "Project name" });
    const budget = screen.getByRole("textbox", { name: "Budget in US dollars" });
    expect(screen.getByRole("link", { name: "Enter a project name." })).toHaveAttribute("href", `#${name.id}`);
    expect(screen.getByRole("link", { name: "Enter an amount such as 1250 or 1250.50." })).toHaveAttribute("href", `#${budget.id}`);
    expect(name).toHaveAttribute("aria-invalid", "true");
    expect(name).toHaveAccessibleDescription("Enter a project name.");
    expect(budget).toHaveAccessibleDescription("Enter an amount such as 1250 or 1250.50.");
    expect(budget).toHaveValue("12,50");
    await expectNoAxeViolations(container);
  });

  test("uses the singular heading for one problem and clears errors that are fixed", async () => {
    const results: ProjectFormState[] = [
      { errors: { budget: "Enter a budget." }, values: { name: "Apollo", budget: "" } },
      { errors: {}, message: "Too many projects created; try again in a minute", values: { name: "Apollo", budget: "5" } },
    ];
    const action = vi.fn(async () => results.shift()!);
    render(<ProjectForm action={action} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Create project" }));
    expect(await screen.findByRole("heading", { name: "There is a problem" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Project name" })).toHaveAttribute("aria-invalid", "false");

    await user.click(screen.getByRole("button", { name: "Create project" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Too many projects created; try again in a minute");
    expect(screen.queryByRole("heading", { name: /problem/ })).toBeNull();
    expect(screen.getByRole("textbox", { name: "Budget in US dollars" })).toHaveAttribute("aria-invalid", "false");
  });

  test("disables the button while the action runs, so a second click does not submit twice", async () => {
    const pending = deferred<ProjectFormState>();
    const action = vi.fn(() => pending.promise);
    render(<ProjectForm action={action} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Create project" }));

    const busy = await screen.findByRole("button", { name: "Creating…" });
    expect(busy).toBeDisabled();
    await user.click(busy);
    expect(action).toHaveBeenCalledTimes(1);

    await act(async () => pending.resolve({ errors: {}, values: { name: "", budget: "" } }));
    expect(screen.getByRole("button", { name: "Create project" })).toBeEnabled();
  });
});

describe("SignInForm", () => {
  test("sends the safe destination with the credentials", async () => {
    const action = vi.fn(async (state: SignInFormState, _formData: FormData) => state);
    render(<SignInForm action={action} next="/projects/abc" />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Username"), "alice");
    await user.type(screen.getByLabelText("Password"), "secret");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    const formData = action.mock.calls[0]![1];
    expect(Object.fromEntries(formData)).toEqual({ next: "/projects/abc", username: "alice", password: "secret" });
  });

  test("focuses the error, keeps the username and clears the password", async () => {
    const action = vi.fn(async (): Promise<SignInFormState> => ({ error: "The username or password is not correct.", username: "alice" }));
    const { container } = render(<SignInForm action={action} next="/projects" />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Username"), "alice");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("The username or password is not correct.");
    expect(alert).toHaveFocus();
    expect(screen.getByLabelText("Username")).toHaveValue("alice");
    expect(screen.getByLabelText("Password")).toHaveValue("");
    await expectNoAxeViolations(container);
  });
});
