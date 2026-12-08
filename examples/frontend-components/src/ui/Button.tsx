import type { ComponentPropsWithRef } from "react";

export type ButtonVariant = "primary" | "secondary" | "danger";

export interface ButtonProps extends ComponentPropsWithRef<"button"> {
  /** One prop for the visual role instead of isPrimary, isDanger and similar flags. */
  variant?: ButtonVariant;
}

// Defaults to type="button": a plain <button> inside a form submits it.
export function Button({ variant = "primary", type = "button", className, ...rest }: ButtonProps) {
  const classes = ["button", `button--${variant}`, className].filter(Boolean).join(" ");
  return <button type={type} className={classes} {...rest} />;
}
