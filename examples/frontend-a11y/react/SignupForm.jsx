import { useId, useRef, useState } from "react";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validate({ name, email }) {
  const errors = {};
  if (!name.trim()) errors.name = "Enter your name.";
  if (!email.trim()) errors.email = "Enter your email address.";
  else if (!EMAIL.test(email.trim())) errors.email = "Enter an email address in the format name@example.com.";
  return errors;
}

// Controlled form with an error summary, per-field errors tied by aria-describedby,
// focus moved to the summary on failure, and a pending state that blocks double submit.
export function SignupForm({ onSubmit }) {
  const [values, setValues] = useState({ name: "", email: "" });
  const [errors, setErrors] = useState({});
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState("");
  const summaryRef = useRef(null);
  const ids = { name: useId(), email: useId() };
  const hasErrors = Object.keys(errors).length > 0;

  async function handleSubmit(event) {
    event.preventDefault();
    if (pending) return;
    const found = validate(values);
    setErrors(found);
    setFailure("");
    if (Object.keys(found).length > 0) {
      // Focus after the summary renders.
      queueMicrotask(() => summaryRef.current?.focus());
      return;
    }
    setPending(true);
    try {
      await onSubmit(values);
    } catch {
      setFailure("We could not create your account. Check your connection and try again.");
    } finally {
      setPending(false);
    }
  }

  const field = (key, label, type) => (
    <div>
      <label htmlFor={ids[key]}>{label}</label>
      {errors[key] && (
        <p id={`${ids[key]}-error`}>
          <span className="visually-hidden">Error: </span>
          {errors[key]}
        </p>
      )}
      <input
        id={ids[key]}
        name={key}
        type={type}
        value={values[key]}
        onChange={(e) => setValues({ ...values, [key]: e.target.value })}
        aria-invalid={errors[key] ? "true" : undefined}
        aria-describedby={errors[key] ? `${ids[key]}-error` : undefined}
        autoComplete={key === "email" ? "email" : "name"}
      />
    </div>
  );

  return (
    <form onSubmit={handleSubmit} noValidate>
      {hasErrors && (
        <div ref={summaryRef} tabIndex={-1} role="group" aria-labelledby="summary-title">
          <h2 id="summary-title">There is a problem</h2>
          <ul>
            {Object.entries(errors).map(([key, message]) => (
              <li key={key}>
                <a href={`#${ids[key]}`}>{message}</a>
              </li>
            ))}
          </ul>
        </div>
      )}
      {field("name", "Full name", "text")}
      {field("email", "Email address", "email")}
      <button type="submit" disabled={pending}>
        {pending ? "Creating account…" : "Create account"}
      </button>
      <p role="status">{failure}</p>
    </form>
  );
}
