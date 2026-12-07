import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { describe, expect, it, vi } from "vitest";
import { SignupForm } from "../../react/SignupForm.jsx";

// jsdom has no layout engine, so color-contrast and other visual rules cannot run here.
// The Playwright suite covers those in a real browser.
async function violations(container) {
  const results = await axe.run(container, { rules: { "color-contrast": { enabled: false } } });
  return results.violations.map((v) => v.id);
}

describe("SignupForm", () => {
  it("has no automated accessibility violations in its initial state", async () => {
    const { container } = render(<SignupForm onSubmit={vi.fn()} />);
    expect(await violations(container)).toEqual([]);
  });

  it("is operated by role and label, the way an assistive technology user finds controls", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue();
    render(<SignupForm onSubmit={onSubmit} />);
    await user.type(screen.getByLabelText("Full name"), "Ada Lovelace");
    await user.type(screen.getByLabelText("Email address"), "ada@example.test");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(onSubmit).toHaveBeenCalledWith({ name: "Ada Lovelace", email: "ada@example.test" });
  });

  it("shows an error summary, moves focus to it, and ties errors to fields", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const { container } = render(<SignupForm onSubmit={onSubmit} />);
    await user.type(screen.getByLabelText("Email address"), "nope");
    await user.click(screen.getByRole("button", { name: "Create account" }));

    expect(onSubmit).not.toHaveBeenCalled();
    const summary = screen.getByRole("group", { name: "There is a problem" });
    await waitFor(() => expect(summary).toHaveFocus());
    expect(screen.getByLabelText("Email address")).toBeInvalid();
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(
      /Error:\s*Enter an email address in the format name@example\.com\./,
    );
    expect(await violations(container)).toEqual([]);
  });

  it("blocks double submits while pending and re-enables after a failure with a clear message", async () => {
    const user = userEvent.setup();
    let reject;
    const onSubmit = vi.fn(() => new Promise((_, r) => (reject = r)));
    render(<SignupForm onSubmit={onSubmit} />);
    await user.type(screen.getByLabelText("Full name"), "Ada");
    await user.type(screen.getByLabelText("Email address"), "ada@example.test");
    await user.click(screen.getByRole("button", { name: "Create account" }));

    const busy = await screen.findByRole("button", { name: "Creating account…" });
    expect(busy).toBeDisabled();
    await user.click(busy);
    expect(onSubmit).toHaveBeenCalledTimes(1);

    reject(new Error("offline"));
    expect(await screen.findByRole("status")).toHaveTextContent("We could not create your account");
    expect(screen.getByRole("button", { name: "Create account" })).toBeEnabled();
    expect(screen.getByLabelText("Full name")).toHaveValue("Ada");
  });
});
