// Progressive enhancement. The form works without this file: the server validates and
// re-renders. This script only avoids a full reload, shows a busy state, and moves focus.
const form = document.querySelector("form[data-enhance]");

if (form) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button[type=submit]");
    const status = form.querySelector("#status");
    if (button.disabled) return; // ignore double submits
    button.disabled = true;
    status.textContent = "Creating your account…";
    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams(new FormData(form)),
        credentials: "same-origin",
      });
      if (response.redirected) {
        window.location.assign(response.url);
        return;
      }
      if (response.status !== 422) throw new Error(`Unexpected status ${response.status}`);
      const doc = new DOMParser().parseFromString(await response.text(), "text/html");
      document.title = doc.title;
      document.querySelector("#form-region").replaceWith(doc.querySelector("#form-region"));
      const summary = document.querySelector("#error-summary");
      if (summary) summary.focus();
    } catch {
      button.disabled = false;
      status.textContent = "We could not reach the server. Check your connection and try again.";
    }
  });
}
