---
id: quality.end-to-end-and-ui-testing
status: draft
owner: Quality Engineering
last_reviewed: 2026-12-10
next_review: 2027-06-10
---
# End-to-end and UI testing

## Objective

Prove that the most important user journeys work through the real interface, in real browsers or devices, with tests that fail only when the product is broken: user-facing locators, assertions that wait for the expected state instead of fixed sleeps, isolated test state, controlled data and network, and visual comparisons only where pixels matter, kept small enough to run on every change.

## Scope

Covers browser end-to-end (E2E) tests, component tests that render in a real or simulated DOM, mobile UI tests, smoke tests after deployment, and visual regression tests: what to test at this level, locators, waiting and assertions, test isolation and data, authentication in tests, network control, environments and browsers, visual comparison, flakiness, and failure diagnostics. The choice of test level, flaky-test quarantine and CI stages are set in the [testing strategy](testing-strategy.md); accessibility checks in [accessibility and semantic HTML](../03-frontend/accessibility-and-semantic-html.md); load testing in [measuring performance](../11-performance-and-scaling/measuring-performance.md). Examples use Playwright because the repository's tested example uses it; the rules apply equally to Cypress, WebdriverIO, Detox, Maestro, Espresso, XCUITest and Flutter integration tests.

## Current context (checked 2026-12-10)

- Playwright's documented best practices are to test user-visible behaviour, keep tests isolated (each test gets a fresh browser context with its own storage), avoid testing third-party sites, prefer role, label and text locators over CSS or XPath, and use web-first assertions such as `toBeVisible()` that retry until a timeout instead of checking state once.
- Playwright locators are strict: an action on a locator that matches more than one element throws instead of picking one, which surfaces ambiguous selectors early.
- Screenshot comparison (`toHaveScreenshot`) is sensitive to operating system, browser version, fonts and GPU rendering; Playwright keeps baselines per browser and platform, and stable results need the same environment for baseline and comparison.
- Larger tests are more likely to be flaky ([testing strategy](testing-strategy.md) cites Google's measurements), so E2E suites stay small and focused on journeys.

## Engineering principles

- **Few journeys, deep confidence.** E2E tests cover the paths whose failure stops users; rules and edge cases belong in unit and integration tests.
- **Test what the user perceives.** Find elements by role, accessible name, label and text, and assert on what is shown, not on implementation details.
- **Wait for states, not for time.** Every wait is an assertion about a condition; a fixed sleep is either too short (flaky) or too long (slow).
- **Each test owns its world.** A test creates the data and session it needs and does not depend on another test or on order.
- **A failure must explain itself.** Traces, screenshots, console and network logs are captured on failure so nobody needs to reproduce it locally first.

## Requirements

### What to test at this level

1. Cover each critical journey (sign-up and sign-in, the core workflow, checkout or payment in the provider's test mode, and any flow with legal or financial impact) with at least one E2E test, and keep the suite small enough to run on every pull request within the stage's time budget. Move combinatorial cases to lower levels.
2. Run a smoke subset against each deployed environment after release (see [release and rollback](../07-devops/release-and-rollback.md)), using dedicated test accounts and without changing real customer data.

### Locators and assertions

3. Locate elements by role and accessible name, label, placeholder only as a last resort, or text, in that order of preference. Use a dedicated test id (`data-testid`) only for elements with no stable user-facing name. Do not use CSS classes, generated ids, DOM position or XPath tied to layout.
4. Assert with retrying, web-first assertions (`await expect(locator).toBeVisible()`, `toHaveText`, `toHaveURL`) and wait for specific conditions (a response, a URL, an element state). Fixed sleeps (`waitForTimeout`, `sleep`) MUST NOT be used to wait for the application.
5. Assert outcomes the user cares about (the confirmation shown, the item in the list, the email received in the test inbox), and verify server-side effects through the API or database where the UI does not show them.

### Isolation and data

6. Tests MUST be independent: runnable alone, in any order and in parallel. Each test creates its own data through APIs or fixtures with unique identifiers and does not rely on data left by another test. Run the suite in parallel (and, where the tool supports it, in random order) in CI to prove it.
7. Sign in through the UI in the tests that test sign-in; other tests reuse an authenticated state created programmatically (API login, saved storage state per worker) to save time. Test accounts are synthetic, scoped to test environments, and their credentials come from CI secrets, never from the repository.
8. Clean up created data or use disposable environments; never point E2E tests at production data. Payments, email, SMS and other providers use sandboxes or test doubles at the boundary.

### Network, time and environment

9. Mock or stub only what you do not own or cannot control (third-party widgets, provider outages); exercise your own backend for real in E2E tests. Use network interception to test failure states (timeouts, `500` responses, offline) deterministically.
10. Control time-dependent behaviour with the tool's clock control or a test hook rather than waiting for real time to pass. Fix locale and time zone in the test configuration, and test other locales deliberately.
11. Run against the browsers and devices in the [browser support policy](../03-frontend/responsive-design-and-browser-compatibility.md): at least one Chromium-based browser on every change and the others (WebKit, Firefox, a mobile viewport or real device) on a schedule or before release, according to the user base.

### Visual comparison

12. Use screenshot comparison only for components or pages where appearance is the requirement (design system components, charts, document rendering, layout across breakpoints), not as a substitute for assertions. Generate and compare baselines in the same pinned environment (container image, browser version, fonts), mask or freeze dynamic content (dates, animations, avatars, ads), disable animations, and set an explicit tolerance. Review every baseline update as a code change.

### Flakiness and diagnostics

13. Capture a trace or video, a screenshot, console errors and failed network requests for every failed test, and keep them as CI artifacts for the retention period.
14. Retries may be enabled in CI to keep the pipeline moving, but a test that passes only on retry is reported as flaky and handled under the [flaky-test rules](testing-strategy.md); it is not counted as a pass in quality metrics.
15. Fail the test on unexpected console errors and uncaught page exceptions unless the test explicitly expects them.

## Recommended practices

- Encapsulate repeated interactions in small helpers or page objects that expose user intents (`signIn(user)`, `addToCart(item)`), not raw selectors, and keep assertions in the test.
- Add automated accessibility scans (axe) to E2E journeys; they catch real defects cheaply, but not all of them.
- Seed test data through the same public or internal APIs the product uses, so the data is valid.
- Shard large suites across CI machines and keep each shard under the stage budget.
- Record a new test with the tool's code generator, then rewrite its locators to user-facing ones.

## Implementation examples

A journey test with user-facing locators, web-first assertions and a network failure case (Playwright):

```javascript
import { expect, test } from "@playwright/test";

test("a new user can create a project", async ({ page }) => {
  await page.goto("/projects/new");
  await page.getByLabel("Project name").fill(`Roadmap ${crypto.randomUUID()}`);
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("status")).toHaveText(/Project created/);
  await expect(page).toHaveURL(/\/projects\/[\w-]+$/);
});

test("shows a retryable error when the API is down", async ({ page }) => {
  await page.route("**/api/projects", (route) => route.fulfill({ status: 503 }));
  await page.goto("/projects/new");
  await page.getByLabel("Project name").fill("Roadmap");
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(page.getByRole("alert")).toContainText("Try again");
});
```

Authentication created once per worker and reused (the sign-in journey itself is tested separately through the UI):

```javascript
// playwright.config.mjs
export default defineConfig({
  fullyParallel: true,
  retries: process.env.CI ? 2 : 0,
  use: { trace: "retain-on-failure", screenshot: "only-on-failure", locale: "en-US", timezoneId: "UTC" },
  projects: [
    { name: "setup", testMatch: /auth\.setup\.mjs/ },
    { name: "chromium", use: { storageState: ".auth/user.json" }, dependencies: ["setup"] },
  ],
});
```

A visual comparison with masked dynamic content and an explicit tolerance:

```javascript
await expect(page.getByRole("region", { name: "Revenue chart" })).toHaveScreenshot("revenue-chart.png", {
  animations: "disabled",
  mask: [page.getByTestId("generated-at")],
  maxDiffPixelRatio: 0.01,
});
```

## Evidence

[`examples/frontend-a11y`](../examples/frontend-a11y/README.md) runs its browser tests in real Chrome with Playwright 1.65.2 in CI. Checked on 2026-12-10 by reading its tests: they locate elements by role (32 uses) and label (14 uses), assert with web-first assertions (`toBeFocused`, `toBeVisible`), use no fixed sleeps, simulate a network failure with `page.route`, emulate user preferences with `emulateMedia`, and run with `fullyParallel: true`. Its README records that deliberate bugs (removing error-summary focus, output encoding, the redirect guard and the CSP header) each made a test fail. The example does not use authentication state reuse, clock control or screenshot comparison; those rules are not exercised in this repository.

## Anti-patterns

- Hundreds of E2E tests that recheck validation rules already covered by unit tests.
- `page.waitForTimeout(3000)` before every assertion; `if (await el.isVisible())` checked once.
- Selectors such as `.btn-primary > span:nth-child(2)` or generated class names.
- Tests that must run in a fixed order, or that share one account and its data.
- Signing in through the UI at the start of every test.
- Mocking your own backend in "end-to-end" tests, so the integration is never exercised.
- Screenshot tests of whole pages with live timestamps, compared across different machines.
- Retries hiding a flaky test that nobody fixes.

## Security considerations

Test accounts and their credentials are real credentials for the test environment: store them in CI secrets, scope them to test data, rotate them, and keep them out of traces and screenshots by masking. Traces, videos and storage-state files capture cookies and tokens; do not commit them, and limit artifact retention and access. Tests that run on untrusted pull requests must not receive secrets for shared environments (see [CI and supply chain](../07-devops/ci-and-supply-chain.md)). E2E tests are a good place to check security behaviour the browser enforces (CSP, redirects, cookie flags), as the example above does.

## Performance considerations

E2E tests are the slowest tests; keep the per-change suite within its stage budget by limiting it to journeys, running in parallel, reusing authentication and seeding data through APIs. Start the application once per run, not per test. Do not use E2E timings as performance measurements; use the methods in [measuring performance](../11-performance-and-scaling/measuring-performance.md).

## Testing requirements

- Each critical journey has an E2E test that runs on every pull request; a deployment smoke subset runs after each release.
- The suite passes when run in parallel and in random order.
- Failure artifacts (trace, screenshot, console and network logs) are produced and kept in CI.
- Flaky tests are tracked and quarantined according to the testing strategy, with owners and deadlines.
- Visual baselines are generated in the pinned CI environment and reviewed when they change.

## AI agent instructions

Add or change E2E tests only for user journeys; put rules and edge cases in lower-level tests. Use role, label and text locators and web-first assertions; never add fixed sleeps. Make every test create its own data and pass in isolation. Do not commit traces, storage-state files or screenshots containing credentials. If a test is flaky, report it and diagnose with the trace instead of adding retries or sleeps. Do not update visual baselines without stating why the change is intended.

## Verification checklist

- [ ] Critical journeys covered; suite within its CI time budget.
- [ ] Locators are user-facing; no layout-bound CSS or XPath; no fixed sleeps.
- [ ] Tests are independent, parallel and order-independent; data is created per test.
- [ ] Authentication reused programmatically except in sign-in tests; test credentials in CI secrets.
- [ ] Own backend exercised for real; third parties and failures stubbed deterministically.
- [ ] Browsers and devices match the support policy.
- [ ] Visual tests pinned to one environment, with masked dynamic content and reviewed baselines.
- [ ] Failure artifacts captured; flaky tests tracked, not hidden by retries.

## References

- [Playwright: Best practices](https://playwright.dev/docs/best-practices), [Locators](https://playwright.dev/docs/locators), [Assertions](https://playwright.dev/docs/test-assertions), [Authentication](https://playwright.dev/docs/auth), [Visual comparisons](https://playwright.dev/docs/test-snapshots), [Clock](https://playwright.dev/docs/clock) and [Trace viewer](https://playwright.dev/docs/trace-viewer); Playwright 1.65.2 used by the repository example; checked 2026-12-10.
- [Testing Library: Guiding principles](https://testing-library.com/docs/guiding-principles) and [Which query should I use?](https://testing-library.com/docs/queries/about/#priority).
- [Martin Fowler: The Practical Test Pyramid](https://martinfowler.com/articles/practical-test-pyramid.html).
- [Google Testing Blog: Flaky Tests at Google and How We Mitigate Them (2016)](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html).
- [W3C WAI-ARIA Authoring Practices: roles and accessible names](https://www.w3.org/WAI/ARIA/apg/).

## Last reviewed

2026-12-10
