---
id: frontend.forms-and-ui-states
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Forms and UI states

## Objective

Let people enter data and understand system status without confusion or data loss: forms that validate usefully, recover from errors, and work under failure, and views that clearly show loading, empty, error, and success states.

## Scope

Covers form structure, validation, error presentation, submission, and the states of data-driven views. General accessibility rules are in [accessibility and semantic HTML](accessibility-and-semantic-html.md); where fetched data lives is in [state management](state-management-and-data-fetching.md); server-side input rules are in [API design](../04-backend/api-design.md).

## Engineering principles

- **The server decides; the client helps.** Client validation gives fast feedback. The server MUST validate every field again because requests can bypass the browser.
- **Never lose the user's work** on a recoverable error.
- **Every state is a designed state.** A blank screen is a bug, not a loading state.

## Requirements

### Form structure

- Use a real `<form>` with `method` and `action` and native controls. Associate every control with a visible `<label for>`; group radios and checkboxes in `fieldset` with `legend`.
- Set `type`, `inputmode`, and `autocomplete` tokens that match the data (`name`, `email`, `new-password`, `current-password`, `one-time-code`, `street-address`); they help users, password managers, and satisfy WCAG 1.3.5.
- Put hint text in the DOM next to the label and reference it with `aria-describedby`. Mark required fields in text, not color alone.
- Do not block paste or disable password managers. Do not clear the form on error.
- Use the right control: `select` or radios for small fixed sets, a combobox pattern only when it follows a full [APG pattern](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/), native `date` input or a clear text format instead of a custom date picker where possible.
- Ask only for what is needed; do not ask for information already given in the same flow (3.3.7).

### Validation

- Validate on the **server** for correctness and authority; return structured errors per field (for example a problem-details body or the re-rendered form). Never trust client-only checks, hidden fields, or disabled controls.
- Validate on the **client** to shorten the feedback loop, using the same rules where practical (shared schema, or the server returns the errors and the client displays them). Duplicated rule copies drift; the examples app avoids this by letting the server render the errors for both enhanced and plain submissions.
- Validate on submit by default. Validate a field on blur after the user has left it, and re-validate on change once it shows an error. Do not show errors while someone is still typing their first entry.
- Messages say what is wrong and how to fix it ("Enter an email address in the format name@example.com"), in plain language, specific to the field. Do not blame; do not use codes alone.
- Do not reject valid input by being too strict: names with apostrophes, hyphens, or non-Latin letters; plus-addressing in emails; long passphrases; international phone numbers.

### Presenting errors

Either of these patterns is acceptable; choose one for the product and use it everywhere:

1. **Error summary plus inline messages** (used by the examples app): on failed submit, render a summary at the top of the form with a heading and one link per error that moves focus to the field; move focus to the summary; set the document title to start with "Error:".
2. **Move focus to the first invalid field** and announce the error, with a summary using `role="alert"` as in the [W3C forms tutorial](https://www.w3.org/WAI/tutorials/forms/notifications/).

In both: show a text error next to each invalid field and connect it with `aria-describedby` (and `aria-invalid="true"`); do not rely on color or an icon alone; keep entered values (never echo passwords back); do not disappear errors on a timer.

### Submission and pending state

- Disable or ignore the submit control while a request is pending to prevent double submits, show a text status ("Creating your account…") in a `role="status"` region, and restore the form with a clear message when the request fails.
- Make non-idempotent submits safe to retry: send an idempotency key where the API supports it. See [API design](../04-backend/api-design.md).
- Handle network failure, timeout, 4xx validation, 401/403, 409 conflict, 429, and 5xx separately; each has different recovery text.
- Warn before navigating away from a form with unsaved changes only when data would be lost.
- Use `POST` (not `GET`) for state changes, protect cookie-authenticated submissions against CSRF, and redirect after success (post/redirect/get) so refresh does not resubmit. See [frontend security](frontend-security.md).

### Progressive enhancement

- The form SHOULD work as a plain HTML form (server validation, full page render) and be enhanced with JavaScript for speed. This keeps the critical path working when scripts fail or are slow to load. In frameworks, use the framework's form-action feature (React `<form action>` and Server Actions, SvelteKit form actions with `use:enhance`) rather than reimplementing it.

### UI states for data-driven views

| State | Requirement |
| --- | --- |
| Loading | Show progress after a short delay (about 300 ms) to avoid flicker; use skeletons that match the final layout to limit layout shift; mark the region `aria-busy="true"` and announce status in text; keep the previous content during refresh where it is still valid. |
| Empty | Explain why it is empty and the next action ("No projects yet. Create one to start tracking work."). Distinguish "no data yet" from "no results for this filter" and offer to clear filters. |
| Error | Say what failed, whether data is safe, and what the user can do (retry, contact). Use `role="alert"` for blocking errors. Keep technical detail out of the UI and in logs. Provide a retry that does not require a page reload. |
| Success | Confirm the outcome in text near where the action happened, in a status region; for destructive actions offer undo where feasible. |
| Disabled | Explain why a control is unavailable (visible text), not only gray styling. Prefer `aria-disabled` plus an explanation when the user needs to discover the control. |
| Partial/stale | Show when data is stale or partially loaded, and let the user refresh. |

## Recommended practices

- Break long forms into steps with a clear progress indication, saving each step. Allow going back without losing data.
- Use inline validation for expensive-to-correct fields (username availability) with a debounce and a status announcement.
- Keep optimistic updates reversible, and show failure and rollback clearly ([state management](state-management-and-data-fetching.md#optimistic-updates)).
- Localize validation messages and formats; do not build messages by concatenating fragments.

## Implementation examples

Field with hint, error, and association (server-rendered; the same shape in any framework):

```html
<div class="field">
  <label for="email">Email address</label>
  <p id="email-error" class="error-text"><span class="visually-hidden">Error: </span>Enter an email address in the format name@example.com.</p>
  <input id="email" name="email" type="email" autocomplete="email"
         aria-describedby="email-error" aria-invalid="true" required>
</div>
```

Progressive enhancement: the script takes over the submit, shows a pending status, and swaps in the server-rendered region (error summary included), then moves focus:

```js
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.disabled) return;           // ignore double submits
  button.disabled = true;
  status.textContent = "Creating your account…";
  const response = await fetch(form.action, { method: "POST", body: new URLSearchParams(new FormData(form)) });
  if (response.redirected) return window.location.assign(response.url);
  /* swap in #form-region from the 422 response, then: */ document.querySelector("#error-summary")?.focus();
});
```

The [examples suite](../examples/frontend-a11y/README.md) verifies: keyboard-only completion, focus on the error summary with value retention and error-to-field association, the same flow with JavaScript disabled, pending and network-failure states, and server rejection of invalid, oversized, and wrongly typed bodies. A React version of the form is tested by role and label.

## Anti-patterns

- Placeholder text as the label; validation only in the browser; `novalidate` removed so native bubbles replace your messages inconsistently.
- Clearing inputs on error; echoing a password back into the page.
- Error messages like "Invalid input"; error shown only by turning a border red.
- A submit button that stays enabled and creates duplicates.
- Infinite spinners with no timeout, error, or retry; "No data" with no explanation.
- Disabling the submit button until the form is valid, without saying what is missing.

## Security considerations

Treat every field as untrusted on the server: length limits, type checks, allowlists, and output encoding when redisplayed (the examples app escapes the name it echoes back). Do not put secrets or tokens in URLs or hidden fields you trust. Limit request size and content type. Use CSRF protection for cookie-authenticated forms, rate limit sensitive forms, and avoid account-enumeration differences in messages for login and password reset. See [frontend security](frontend-security.md) and [authentication](../06-security/authentication.md).

## Performance considerations

Debounce expensive validation calls, avoid layout shift when messages appear (reserve space or place the summary above the form), and keep form pages light so they work on slow connections. Delay spinners briefly to avoid flashes.

## Testing requirements

- Test keyboard-only completion, error summary focus, field association, value retention, and the no-JavaScript path.
- Test pending, success, validation-error, network-error, and server-error states, and the double-submit guard.
- Test the server directly with invalid, oversized, and mistyped payloads.
- Test each UI state with an automated accessibility scan.

## AI agent instructions

Build forms with native elements and labels. Validate on the server and display its errors; add client checks only to improve feedback. Implement and test every state of a data-driven view, including empty and error, and tell the user which states you exercised. Do not log or echo passwords or tokens.

## Verification checklist

- [ ] Every control has a label, correct `type` and `autocomplete`, and associated hint and error text.
- [ ] Server validation exists and rejects bad input independent of the client.
- [ ] Error summary or first-error focus, messages that say how to fix, entered values kept.
- [ ] Pending state prevents double submit; failures are recoverable and explained.
- [ ] Loading, empty, error, success, and disabled states designed and tested.
- [ ] Works without JavaScript or degrades safely; accessibility scan clean on each state.

## References

- [W3C WAI: Forms tutorial, User notification](https://www.w3.org/WAI/tutorials/forms/notifications/) and [Form validation](https://www.w3.org/WAI/tutorials/forms/validation/); checked 2026-12-07.
- WCAG 2.2 success criteria [1.3.5 Identify Input Purpose](https://www.w3.org/WAI/WCAG22/Understanding/identify-input-purpose.html), [3.3.1 Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html), [3.3.3 Error Suggestion](https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion.html), [3.3.7 Redundant Entry](https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html), and [4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).
- [MDN: HTML autocomplete attribute](https://developer.mozilla.org/docs/Web/HTML/Attributes/autocomplete) and [Client-side form validation](https://developer.mozilla.org/docs/Learn_web_development/Extensions/Forms/Form_validation).
- [GOV.UK Design System: Error summary](https://design-system.service.gov.uk/components/error-summary/).
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).
- Executable evidence: [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-07
