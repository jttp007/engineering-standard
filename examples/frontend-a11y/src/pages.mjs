import { escapeHtml as h } from "./html.mjs";

export const TITLE_SUFFIX = "Example app";

export function layout({ title, body, lang = "en" }) {
  return `<!doctype html>
<html lang="${lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${h(title)} | ${TITLE_SUFFIX}</title>
<link rel="stylesheet" href="/static/app.css">
<script src="/static/app.js" defer></script>
</head>
<body>
<a class="skip-link" href="#main">Skip to main content</a>
<header><p class="brand">Example app</p>
<nav aria-label="Primary"><ul><li><a href="/signup">Sign up</a></li><li><a href="/list">Projects</a></li></ul></nav></header>
<main id="main" tabindex="-1">
${body}
</main>
<footer><p>Fictional example for the engineering standards. Not a real service.</p></footer>
</body>
</html>`;
}

function field({ id, label, type = "text", value = "", error, hint, autocomplete, extra = "" }) {
  const describedBy = [hint ? `${id}-hint` : "", error ? `${id}-error` : ""].filter(Boolean).join(" ");
  return `<div class="field">
<label for="${id}">${h(label)}</label>
${hint ? `<p id="${id}-hint" class="hint">${h(hint)}</p>` : ""}
${error ? `<p id="${id}-error" class="error-text"><span class="visually-hidden">Error: </span>${h(error)}</p>` : ""}
<input id="${id}" name="${id}" type="${type}" value="${h(value)}" autocomplete="${autocomplete}"${
    describedBy ? ` aria-describedby="${describedBy}"` : ""
  }${error ? ' aria-invalid="true"' : ""} ${extra}>
</div>`;
}

export function signupRegion({ values = {}, errors = {} } = {}) {
  const keys = Object.keys(errors);
  const summary = keys.length
    ? `<div class="error-summary" id="error-summary" tabindex="-1" role="group" aria-labelledby="error-summary-title">
<h2 id="error-summary-title">There is a problem</h2>
<ul>${keys.map((k) => `<li><a href="#${k}">${h(errors[k])}</a></li>`).join("")}</ul>
</div>`
    : "";
  return `<div id="form-region">
${summary}
<form method="post" action="/signup" data-enhance novalidate>
${field({ id: "name", label: "Full name", value: values.name, error: errors.name, autocomplete: "name", extra: "required" })}
${field({ id: "email", label: "Email address", type: "email", value: values.email, error: errors.email, autocomplete: "email", extra: "required spellcheck=\"false\"" })}
${field({ id: "password", label: "Password", type: "password", error: errors.password, hint: "At least 12 characters. A long passphrase works well.", autocomplete: "new-password", extra: "required minlength=\"12\"" })}
<button type="submit">Create account</button>
<p id="status" class="status" role="status"></p>
</form>
</div>`;
}

export function signupPage(state) {
  const hasErrors = state && state.errors && Object.keys(state.errors).length > 0;
  return layout({
    title: hasErrors ? "Error: Create your account" : "Create your account",
    body: `<h1>Create your account</h1>\n${signupRegion(state)}`,
  });
}

export function welcomePage({ name, next }) {
  return layout({
    title: "Welcome",
    body: `<h1>Welcome, ${h(name)}</h1>
<p>Your account was created.</p>
<p><a class="button" href="${h(next)}">Continue</a></p>`,
  });
}

const PROJECTS = [
  { id: 1, name: "Billing migration", status: "In progress" },
  { id: 2, name: "Onboarding emails", status: "Planned" },
];

export function listPage(state) {
  let region;
  if (state === "loading") {
    region = `<div id="projects" aria-busy="true"><p role="status">Loading projects…</p></div>`;
  } else if (state === "empty") {
    region = `<div id="projects"><h2>No projects yet</h2>
<p>Projects you create appear here. Create one to start tracking work.</p>
<p><a class="button" href="/signup">Create your first project</a></p></div>`;
  } else if (state === "error") {
    region = `<div id="projects" class="error-panel" role="alert"><h2>Projects could not be loaded</h2>
<p>Check your connection and try again. Your data was not changed.</p>
<p><a class="button" href="/list">Try again</a></p></div>`;
  } else {
    // A focusable, labelled scroll region keeps table semantics on narrow screens.
    region = `<div id="projects" class="table-scroll" role="region" aria-labelledby="projects-caption" tabindex="0"><table>
<caption id="projects-caption">Your projects</caption>
<thead><tr><th scope="col">Project</th><th scope="col">Status</th></tr></thead>
<tbody>${PROJECTS.map((p) => `<tr><th scope="row">${h(p.name)}</th><td>${h(p.status)}</td></tr>`).join("")}</tbody>
</table></div>`;
  }
  return layout({ title: "Projects", body: `<h1>Projects</h1>\n${region}` });
}

// Deliberately inaccessible page. Used only to prove the automated checks can fail.
export function badFixturePage() {
  return `<!doctype html>
<html>
<head><meta charset="utf-8"><link rel="stylesheet" href="/static/bad.css"></head>
<body>
<div class="low">Create your account</div>
<img src="/static/logo.svg">
<input type="text" name="email" placeholder="Email">
<div class="btn">Submit</div>
</body>
</html>`;
}

export function cspDemoPage() {
  return layout({
    title: "CSP demo",
    body: `<h1>CSP demo</h1><p>The inline script below must not run.</p>
<script>window.__inlineScriptRan = true;</script>`,
  });
}
