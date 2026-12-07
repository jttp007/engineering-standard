/**
 * @typedef {{ field: string, code: string }} FieldError
 * @typedef {{ email: string, role: "member" | "viewer", displayName: string | null }} CreateUser
 * @typedef {{ ok: true, value: CreateUser } | { ok: false, errors: FieldError[] }} Result
 */

const ROLES = /** @type {const} */ (["member", "viewer"]);
const KNOWN = new Set(["email", "role", "displayName"]);
const CONTROL = /\p{Cc}/u;

/** @param {unknown} value @returns {value is Record<string, unknown>} */
function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** @param {unknown} raw @returns {string | FieldError} */
function parseEmail(raw) {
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

/** @param {unknown} raw @returns {string | null | FieldError} */
function parseDisplayName(raw) {
  if (raw === undefined) return null;
  if (typeof raw !== "string") return { field: "displayName", code: "invalid_type" };
  const name = raw.trim();
  if (name === "") return { field: "displayName", code: "required" };
  if (CONTROL.test(name)) return { field: "displayName", code: "invalid_characters" };
  if ([...name].length > 80) return { field: "displayName", code: "too_long" };
  return name;
}

/**
 * Validate untrusted input. JSDoc types are not runtime checks: every field is verified here.
 * @param {unknown} input
 * @returns {Result}
 */
export function parseCreateUser(input) {
  if (!isRecord(input)) return { ok: false, errors: [{ field: "$", code: "not_object" }] };
  /** @type {FieldError[]} */
  const errors = [];

  const email = parseEmail(input["email"]);
  if (typeof email !== "string") errors.push(email);

  const rawRole = input["role"];
  /** @type {CreateUser["role"]} */
  let role = "member";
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

  if (typeof email !== "string" || (displayName !== null && typeof displayName === "object") || errors.length > 0) {
    return { ok: false, errors };
  }
  return { ok: true, value: { email, role, displayName } };
}
