export type FieldError = { readonly field: string; readonly code: string };
export type CreateUser = {
  readonly email: string;
  readonly role: "member" | "viewer";
  readonly displayName: string | null;
};
export type Result<T> = { readonly ok: true; readonly value: T } | { readonly ok: false; readonly errors: readonly FieldError[] };

const ROLES = ["member", "viewer"] as const;
const KNOWN = new Set(["email", "role", "displayName"]);
// Unicode category Cc: C0 controls, DEL, and C1 controls.
const CONTROL = /\p{Cc}/u;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseEmail(raw: unknown): string | FieldError {
  if (raw === undefined) return { field: "email", code: "required" };
  if (typeof raw !== "string") return { field: "email", code: "invalid_email" };
  const email = raw.trim();
  const at = email.indexOf("@");
  const valid =
    [...email].length >= 3 && [...email].length <= 254 &&
    at > 0 && at === email.lastIndexOf("@") && at < email.length - 1 &&
    !/\s/u.test(email) && !CONTROL.test(email) &&
    email.slice(at + 1).includes(".") && !email.endsWith(".");
  return valid ? email : { field: "email", code: "invalid_email" };
}

function parseDisplayName(raw: unknown): string | null | FieldError {
  if (raw === undefined) return null;
  if (typeof raw !== "string") return { field: "displayName", code: "invalid_type" };
  const name = raw.trim();
  if (name === "") return { field: "displayName", code: "required" };
  if (CONTROL.test(name)) return { field: "displayName", code: "invalid_characters" };
  // Length is counted in code points, not UTF-16 code units.
  if ([...name].length > 80) return { field: "displayName", code: "too_long" };
  return name;
}

/** Validate untrusted input. The return type is only as good as these checks: a cast would not validate anything. */
export function parseCreateUser(input: unknown): Result<CreateUser> {
  if (!isRecord(input)) return { ok: false, errors: [{ field: "$", code: "not_object" }] };
  const errors: FieldError[] = [];

  const email = parseEmail(input["email"]);
  if (typeof email !== "string") errors.push(email);

  const rawRole = input["role"];
  let role: CreateUser["role"] = "member";
  if (rawRole !== undefined) {
    const found = ROLES.find((r) => r === rawRole);
    if (found === undefined) errors.push({ field: "role", code: "invalid_role" });
    else role = found;
  }

  const displayName = parseDisplayName(input["displayName"]);
  if (displayName !== null && typeof displayName === "object") errors.push(displayName);

  for (const key of Object.keys(input).filter((k) => !KNOWN.has(k)).sort()) {
    errors.push({ field: key, code: "unknown_field" });
  }

  if (errors.length > 0 || typeof email !== "string" || (displayName !== null && typeof displayName === "object")) {
    return { ok: false, errors };
  }
  return { ok: true, value: { email, role, displayName } };
}
