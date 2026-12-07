// Server-authoritative validation. The browser's checks improve feedback; these checks decide.
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const MESSAGES = {
  nameRequired: "Enter your name.",
  emailRequired: "Enter your email address.",
  emailFormat: "Enter an email address in the format name@example.com.",
  passwordRequired: "Enter a password.",
  passwordLength: "Password must be at least 12 characters.",
};

export function validateSignup(input) {
  const values = {
    name: String(input.name ?? "").trim(),
    email: String(input.email ?? "").trim(),
    password: String(input.password ?? ""),
  };
  const errors = {};
  if (!values.name) errors.name = MESSAGES.nameRequired;
  if (!values.email) errors.email = MESSAGES.emailRequired;
  else if (values.email.length > 254 || !EMAIL.test(values.email)) errors.email = MESSAGES.emailFormat;
  if (!values.password) errors.password = MESSAGES.passwordRequired;
  else if (values.password.length < 12) errors.password = MESSAGES.passwordLength;
  return { values, errors, valid: Object.keys(errors).length === 0 };
}
