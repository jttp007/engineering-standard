import type { ComponentPropsWithRef } from "react";

export interface ExternalLinkProps extends Omit<ComponentPropsWithRef<"a">, "target" | "rel"> {
  href: string;
}

// Only absolute http and https URLs. Anything else (javascript:, data:, relative paths) renders
// as plain text, so a stored or user-supplied value cannot become a script link.
export function safeExternalUrl(href: string): string | undefined {
  try {
    const url = new URL(href);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : undefined;
  } catch {
    return undefined;
  }
}

export function ExternalLink({ href, children, className, ...rest }: ExternalLinkProps) {
  const safe = safeExternalUrl(href);
  if (safe === undefined) return <span className={className}>{children}</span>;
  return (
    <a href={safe} target="_blank" rel="noopener noreferrer" className={["link", className].filter(Boolean).join(" ")} {...rest}>
      {children}
      <span className="visually-hidden"> (opens in a new tab)</span>
    </a>
  );
}
