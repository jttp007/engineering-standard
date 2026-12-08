import { useId, type ComponentPropsWithRef, type ReactNode } from "react";

export interface TextFieldProps extends Omit<ComponentPropsWithRef<"input">, "children"> {
  label: ReactNode;
  hint?: ReactNode;
  error?: ReactNode;
}

// The label, hint and error are part of the component, so every caller gets the same associations.
export function TextField({ label, hint, error, id, "aria-describedby": extraDescribedBy, ...inputProps }: TextFieldProps) {
  const generated = useId();
  const fieldId = id ?? generated;
  const hintId = `${fieldId}-hint`;
  const errorId = `${fieldId}-error`;
  const describedBy = [hint ? hintId : undefined, error ? errorId : undefined, extraDescribedBy]
    .filter(Boolean)
    .join(" ") || undefined;
  return (
    <div className="field">
      <label className="field__label" htmlFor={fieldId}>{label}</label>
      {hint ? <p className="field__hint" id={hintId}>{hint}</p> : null}
      {error ? (
        <p className="field__error" id={errorId}>
          <span className="visually-hidden">Error: </span>
          {error}
        </p>
      ) : null}
      <input
        className="field__input"
        id={fieldId}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        {...inputProps}
      />
    </div>
  );
}
