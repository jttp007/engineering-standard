---
id: technology.frontend.nextjs
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Next.js

## Version context

- On 2026-12-07 the latest stable `next` is **16.5.0** (npm `latest`, published 2026-12-02; Node.js 20.9 or newer). Next.js 16 is **Active LTS** and Next.js 15 is **Maintenance LTS** under the official support policy (the page says 15.x security releases continue through 2027-01-31). Versions 14 and earlier are unsupported.
- Next.js tracks React; confirm the React version your Next.js release requires. Recent releases use the App Router with React Server Components as the default model; the Pages Router remains for existing applications.
- Next.js uses its own bundler pipeline, not Vite; the [Vite guide](vite.md) does not apply to it. Choose Vite for client-only single-page apps and Next.js when you want its server rendering and routing model.
- Upgrade within the supported lines promptly. Security advisories have affected middleware, image optimization, and server features; subscribe to advisories and patch within the SLA in [vulnerability management](../../06-security/vulnerability-management.md).
- Next.js 16 documents the request interception file as `proxy.ts` (earlier versions call it `middleware.ts`); check the name and behavior for your version.
- Next.js changes caching defaults between majors. Read the upgrade guide and re-verify caching behavior with tests when upgrading.

## Recommended architecture

- Prefer the App Router for new work. Default to **Server Components**; add `"use client"` only at the smallest interactive leaf. Client components cannot import server-only modules.
- Decide per route: static, revalidated (ISR), dynamic server rendering, or streaming with `Suspense`; record the choice (see [rendering and performance](../../03-frontend/rendering-and-performance.md)). Know which data and APIs make a route dynamic.
- Fetch data in Server Components or route handlers close to where it is used; do not fetch your own API from the server through the public network when you can call the data layer directly.
- Put authorization in a **data access layer** that every server component, route handler, and Server Function calls, not only in middleware or layouts. Layouts do not re-render on every navigation, so they are not a safe place for the only check.
- Treat Route Handlers and Server Functions (`"use server"`) as public HTTP endpoints.
- Keep business logic in framework-free modules so it is testable and portable.

## Project structure

```text
app/                 routes (page.tsx, layout.tsx, loading.tsx, error.tsx, route.ts)
  (marketing)/       route groups
  dashboard/
components/          shared UI; client components marked "use client"
lib/                 data access layer, validation, auth helpers (server-only)
public/              static files
next.config.ts       headers, images, redirects
```

Use `import "server-only"` in modules that must never reach the client.

## Coding conventions

- Use `loading.tsx`, `error.tsx`, and `not-found.tsx` per route segment so each route has loading, error, and empty states.
- Use the framework `Link`, `Image`, and `next/font` components, configured to the rules in [rendering and performance](../../03-frontend/rendering-and-performance.md): image dimensions, `priority` for the LCP image, self-hosted fonts.
- Validate all input to route handlers and Server Functions with a schema (for example Zod); never trust form data, query strings, headers, or cookies.
- Prefer `<form action={serverFunction}>` for mutations so forms work without JavaScript, then enhance with `useActionState` and `useFormStatus`; follow [forms and UI states](../../03-frontend/forms-and-ui-states.md). Revalidate with `revalidatePath` or `revalidateTag` after mutations.
- Use TypeScript strict mode and the built-in ESLint config.

## Dependency management

- Pin `next`, `react`, `react-dom`, and `eslint-config-next` to matching exact versions; commit the lockfile; use `npm ci`.
- Review packages that run on the server for bundling and edge-runtime compatibility. Keep the number of client-side dependencies small; analyze bundles with `@next/bundle-analyzer`.

## Security requirements

- Do not rely on middleware alone for authorization. CVE-2025-29927 allowed a request header to skip middleware on affected versions; verify the authorization in the data layer and keep Next.js patched.
- Set a CSP with per-request nonces (middleware or proxy) and the security headers from [frontend security](../../03-frontend/frontend-security.md) through `headers()` in `next.config`.
- Only variables prefixed `NEXT_PUBLIC_` are exposed to the browser; review that list, and never prefix a secret. Do not pass secrets or full records from Server Components to Client Components; the props are serialized to the browser.
- Server Functions need authentication, authorization, input validation, and rate limiting. Do not trust the closure variables or the function identifier alone.
- Configure `images.remotePatterns` narrowly; validate redirect targets; set cookies `HttpOnly`, `Secure`, `SameSite`.
- Be careful with `dangerouslySetInnerHTML`, `next/script`, and third-party tags.

## Testing strategy

- Unit-test framework-free logic and the data access layer; test client components with Testing Library and axe.
- Run end-to-end tests with Playwright against a production build (`next build && next start`), including keyboard navigation, security headers, auth boundaries for each protected route and Server Function, and no-JavaScript form submission.
- Server Components that are async are best covered by end-to-end tests rather than unit tests.
- Test cache behavior (static versus dynamic, revalidation) explicitly after upgrades.

## Performance considerations

- Stream with `Suspense` so slow data does not block the shell; avoid sequential waterfalls by starting independent fetches in parallel.
- Keep client JavaScript small: server-first components, dynamic `import()` for heavy client widgets, and no large libraries in client components.
- Use the `Image` component with proper `sizes`, `next/font`, and the Core Web Vitals reporting hook to send field data.
- Set cache lifetimes and `Cache-Control` per route; do not cache personalized responses publicly.

## Deployment standards

- Build in CI with `next build`; run `next start` in a container (`output: "standalone"`), or deploy to a platform that supports your features. Check that your host supports the features you use (ISR, streaming, image optimization, middleware).
- Run behind a CDN with immutable caching for `/_next/static`. Persist the ISR or data cache correctly across multiple instances (shared cache handler) and keep consistent build IDs across instances.
- Provide health checks, structured logs, and error reporting; use deployment IDs or version skew protection where available.
- Gate deploys on type check, lint, tests, bundle budgets, and audit.

## Common anti-patterns

- Marking whole layouts `"use client"`, which defeats server rendering.
- Authorization only in middleware or layouts; trusting hidden UI.
- Passing secrets or entire database rows into Client Components.
- Fetching from your own API route inside a Server Component.
- Unvalidated Server Function input; missing rate limits.
- Caching personalized data publicly; unclear static versus dynamic behavior.
- Disabling TypeScript or ESLint errors in the build to ship.

## Production readiness checklist

- [ ] Supported Next.js line pinned with matching React; advisories monitored.
- [ ] Authorization enforced in a server-side data layer for every route, handler, and Server Function.
- [ ] CSP with nonces and security headers configured; `NEXT_PUBLIC_` list reviewed.
- [ ] `loading`, `error`, and `not-found` states per route segment.
- [ ] Rendering mode and cache behavior documented and tested.
- [ ] Playwright and axe checks pass against a production build.
- [ ] Core Web Vitals reported; bundle budgets enforced; rollback tested.

## Implementation examples

A Server Function with validation and authorization in the data layer:

```ts
"use server";
import { z } from "zod";
import { requireUser } from "@/lib/auth"; // throws if not signed in
import { updateProfile } from "@/lib/data";

const schema = z.object({ displayName: z.string().trim().min(1).max(80) });

export async function saveProfile(_prev: unknown, formData: FormData) {
  const user = await requireUser();
  const parsed = schema.safeParse({ displayName: formData.get("displayName") });
  if (!parsed.success) return { errors: parsed.error.flatten().fieldErrors };
  await updateProfile(user.id, parsed.data);
  return { ok: true };
}
```

The general patterns (server validation, error summary, CSP, redirect guard) are proven with a plain Node server in [frontend examples](../../examples/frontend-a11y/README.md); this repository does not yet include a Next.js application.

## References

- [Next.js documentation](https://nextjs.org/docs); checked 2026-12-07.
- [Next.js support policy](https://nextjs.org/support-policy).
- [Next.js: Data security](https://nextjs.org/docs/app/guides/data-security).
- [Next.js: Content Security Policy](https://nextjs.org/docs/app/guides/content-security-policy).
- [Next.js: Self-hosting](https://nextjs.org/docs/app/guides/self-hosting).
- [CVE-2025-29927 advisory](https://github.com/advisories/GHSA-f82v-jwr5-mffw).
- npm registry data for `next` (latest 16.5.0), read 2026-12-07.

## Last reviewed

2026-12-07
