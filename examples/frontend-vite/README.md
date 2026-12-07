# Vite build example

Executable evidence for the [Vite guide](../../14-technology-standards/frontend/vite.md). A tiny React application is built with Vite 8, and tests inspect the production output.

## What is covered

| Check | Why it matters |
| --- | --- |
| `VITE_`-prefixed variable appears in the bundle | Shows that prefixed values are public. |
| Unprefixed variable (read by the code) does not appear | Shows the default protection works. |
| Prefixing a secret with `VITE_` publishes it | Proves the pitfall is real. |
| No inline scripts or inline event handlers in `dist/index.html` | Works with `script-src 'self'`. |
| Fingerprinted asset names | Safe immutable caching. |
| Lazy import creates a separate chunk | Code splitting works. |
| No source maps by default; manifest written | Safe default; backend integration. |
| 170 KB gzip JavaScript budget; budget script fails when exceeded | Budget as a test, and the check can fail. |

## Run it

Requires Node.js 20.19+ or 22.12+.

```bash
cd examples/frontend-vite
npm ci
npm test
npm run dev      # local development server on 127.0.0.1
```

## Recorded result

On 2026-12-07 all 9 tests passed with Vite 8.4.1, @vitejs/plugin-react 6.3.1, React 19.3.1, and Node.js 22.23.5. Two mutations were tried: setting `envPrefix: ""` made the build tests fail, and adding an inline `<script>` to `index.html` failed the CSP check.

## Limits

- It checks build output, not browser behavior; browser tests for accessibility and CSP are in [frontend-a11y](../frontend-a11y/README.md).
- The dev server, server rendering, library mode, and plugin behavior are not exercised.
- Size numbers describe this tiny app and are not a performance claim.
