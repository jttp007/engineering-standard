---
id: quality.testing-strategy
status: draft
owner: Quality Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Testing strategy

## Objective

Give fast, trustworthy evidence that a change does what it should and breaks nothing that matters, by choosing tests by risk, keeping them deterministic and isolated, and measuring whether they would notice a bug, instead of counting tests or chasing a coverage number.

## Scope

Covers how to choose tests for a change, test levels and test doubles, deterministic and isolated tests, test data, flaky tests and quarantine, contract tests and compatibility rules, property-based testing, coverage, mutation testing, CI stages, test environments, and strategies for common project types. Specialized testing has its own pages: [end-to-end and UI testing](end-to-end-and-ui-testing.md), [security testing](../06-security/security-testing.md), [accessibility](../03-frontend/accessibility-and-semantic-html.md), [load and performance tests](../11-performance-and-scaling/measuring-performance.md), [schema migrations](../05-databases/migrations-and-schema-evolution.md), and failure handling under [overload](../12-reliability-and-sre/overload-and-degradation.md). Pipeline security and gates are in [CI and supply chain](../07-devops/ci-and-supply-chain.md). Use the [test plan template](../17-templates/test-plan.md) for larger changes.

## Current context (checked 2026-12-07)

- **Flakiness is common even with strong engineering.** Google reported a continual rate of about 1.5 % of all test runs giving a flaky result, and that almost 16 % of its tests had some level of flakiness; its tooling reruns failing tests and automatically quarantines tests whose flakiness is too high (John Micco, 2016). A follow-up analysis found that larger tests are more likely to be flaky: flakiness correlated with binary size (r² = 0.82) and memory use (r² = 0.76) as a continuous function, not a step (Jeff Listfield, 2017).
- **Coverage is a diagnostic, not a goal.** Google's guidance gives 60 % as "acceptable", 75 % as "commendable", and 90 % as "exemplary" for a project, says per-commit coverage goals of 99 % are reasonable with 90 % as a good lower threshold, warns that pressure to hit the number "almost never yields the desired outcome", and names mutation testing as a better way to check that tests assert on failures (Arguelles, Ivanković, and Bender, 2020).
- **Property-based testing tools support reproducible CI runs.** Hypothesis for Python (6.170.32 when checked) has named settings profiles loaded per environment and a `derandomize` setting that makes runs deterministic. Equivalent tools exist for other languages (for example fast-check, jqwik, QuickCheck, proptest).
- **Contract testing checks each side of an integration in isolation.** Pact describes contract testing this way and notes that consumer-driven contracts test only what consumers actually use; it fits best where one organization controls both consumers and providers. A provider whose consumers are unknown (a public API) is checked against its published contract, such as an OpenAPI document, instead.

## Engineering principles

- **Test by risk.** The effort spent testing a change follows what it would cost if the change were wrong: money, security, data loss, and privacy first.
- **A test is worth what it would catch.** A test that cannot fail when the behavior is wrong is noise; coverage shows what ran, not what was checked.
- **Determinism is a requirement.** A test that fails without a code change trains people to ignore failures.
- **Fast feedback first.** Most checks run in seconds on every change; slower checks run where their cost is justified.
- **Test behavior, not implementation.** Tests assert what callers and users can observe, so refactoring does not break them.

## Requirements

1. **Risk-based selection.** For each change, list what could go wrong and how bad it would be, and choose tests to match. Changes to money, authentication and authorization, personal data, data deletion or migration, concurrency, and public contracts need boundary and negative cases (invalid, unauthorized, duplicate, late, concurrent) as well as the happy path. Record the reasoning in the pull request; use the [test plan template](../17-templates/test-plan.md) for large or high-risk changes.
2. **Regression tests for fixes.** Every bug fix adds a test that fails on the old code and passes on the fix. Check the failure once by running the new test against the old code.
3. **The right level for each risk.** Unit tests for rules and calculations; integration tests against real instances of the dependencies you own (the same database engine and version as production, a real broker) for persistence, queries, transactions, and messaging; contract tests at boundaries between independently deployed services; a small number of end-to-end tests for the critical user journeys. Do not replace integration tests with mocks of your own database, and do not use end-to-end tests to cover rules a unit test could check.
4. **Test doubles at boundaries you do not own.** Use fakes or stubs for third-party services, payment providers, e-mail, and clocks, and keep each double honest with a contract or recorded-response check against the real service (in a sandbox) on a schedule. Never mock the code under test or assert on private calls.
5. **Determinism.** Inject the clock and time zone; seed random generators and print the seed on failure; wait for conditions with timeouts instead of fixed sleeps; never call the internet from unit or integration tests; and make tests independent of order (run them in random order or in parallel to prove it). Locale, time zone, and floating-point behavior are set explicitly where results depend on them.
6. **Isolation and cleanup.** Each test creates the data it needs and removes it (roll back a transaction, use a unique schema, namespace, or temporary directory), shares no mutable state with other tests, and leaves nothing running. Tests that need a shared resource (a container, a server) start it once per run and isolate their data inside it.
7. **Safe test data.** Use synthetic data or properly masked extracts; never copy production personal data, payment data, or secrets into tests, fixtures, logs, or snapshots. Test credentials are fake or scoped to test accounts, and obviously so.
8. **Flaky tests are defects.** A test is flaky when it passes and fails on the same code. Detect flakiness from repeated runs on the same commit (automatic retries, scheduled reruns of the main branch). Retries may be used to detect flakiness but must be reported, never used to hide it. A flaky test is fixed or quarantined within one working day of being found.
9. **Quarantine with limits.** A quarantined test keeps running and reporting, but its failures do not block merges. Every quarantine entry has an owner, a tracking issue, and an expiry date at most 30 days after it was added; expired or ownerless entries stop protecting the test, so it blocks again. A test is deleted only by its owner, with the risk it covered handled another way.
10. **Contracts and compatibility.** Independently deployed producers and consumers check their contracts in CI on both sides: consumer-driven contracts where you control both, and checks against the published schema (OpenAPI, JSON Schema, Protocol Buffers, Avro) with an automated breaking-change check where you do not. Compatibility depends on direction: a provider may add response fields but not remove, retype, or make optional the ones consumers read; it may stop reading request fields or add optional ones, but not require new ones. Consumers ignore fields they do not know (tolerant readers).
11. **Property-based tests for wide input spaces.** Use them for parsers and serializers (round trips), calculations with money, dates, and units, merging and sorting, state machines, and anything with many edge cases. CI runs a fixed, reproducible set of inputs; a scheduled or local run explores new inputs; every failure found is added as an explicit example so CI keeps checking it.
12. **Coverage as a diagnostic.** Measure line and branch coverage on every change and show uncovered changed lines in code review. Gate on coverage of the changed lines (90 % as a floor, unless the reviewer accepts a stated reason), not on a global percentage. Never add assertion-free tests or coverage exclusions to reach a number.
13. **Mutation testing where it matters.** Run mutation testing on the modules where a missed bug is most expensive (money, authorization, parsing, core domain rules), on changed code or on a schedule. Each surviving mutant is either killed with a new test or recorded as equivalent (a change that cannot alter behavior).
14. **CI stages with time budgets.** Order checks so fast ones fail first: formatting, lint, types, and unit tests; then integration and contract tests; then end-to-end, accessibility, and security scans; then load, soak, and mutation tests on a schedule or before release. Give each stage a time budget and treat exceeding it as a defect to fix (parallelize, shard, or move tests to the right level), not a reason to skip tests.
15. **Representative environments.** Integration and end-to-end environments are created from code, use the same versions and configuration as production where it matters, and are recreated rather than repaired. Testing in production is limited to safe forms (synthetic checks, canaries, feature flags, dark launches) with production data protections in force.
16. **Test code is production code.** Tests have clear names that state the behavior, one reason to fail, no conditional logic, and helpers instead of copy-paste. They are reviewed, linted, and type-checked like the rest of the code.

## Recommended practices

- Write the test first when fixing a bug or when the behavior is easy to state; it proves the test can fail.
- Prefer a few precise assertions on outputs and observable side effects over snapshots of whole structures; when snapshots are used, keep them small and review their diffs.
- Run tests in random order and in parallel by default so hidden coupling shows up early.
- Track the slowest tests and the flakiest tests as a weekly report with owners, alongside build times.
- Use test impact analysis (running only the tests affected by a change) to speed up pre-merge runs, but keep a full run on the main branch.
- Keep the end-to-end suite to journeys whose failure would stop users (sign-in, checkout, the core workflow) and make each one independent.
- For libraries and SDKs, test every supported runtime and dependency version in a matrix, and run the documentation's code samples as tests.

## Implementation examples

The tested [testing example](../examples/testing/README.md) shows each technique and what it finds.

**Property-based tests find what typical examples miss.** A function that merges booked time ranges passes five typical example tests, including touching and overlapping ranges, in both a correct and a buggy version. A property (the merged ranges cover exactly the booked time) finds the bug and shrinks it to two ranges, one inside the other:

```python
@given(bookings)
def test_merging_covers_exactly_the_booked_time(intervals: list[Interval]) -> None:
    assert covered(merge(intervals)) == covered(intervals)
```

CI runs a fixed, derandomized profile so that every run checks the same inputs:

```python
settings.register_profile("repro", derandomize=True, database=None, deadline=None)
settings.register_profile("explore", max_examples=2_000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "repro"))
```

**Mutation testing measures whether tests would notice a bug.** A discount function (10 % off at or above 100.00) has two test files that both pass and both execute every line. Three planted bugs tell them apart:

| Mutation | Weak tests (two typical cases) | Strong tests (boundary and refusal cases) |
| --- | --- | --- |
| `>=` changed to `>` at the threshold | Survived | Caught |
| Discount rate changed | Caught | Caught |
| Negative-total check removed | Survived | Caught |

**Quarantine does not block, but it expires.** The merge gate reports a quarantined failure to its owner without blocking; the same failure blocks again once the entry has expired or has no owner, and an entry without a tracking issue or longer than 30 days fails the policy check.

**Compatibility depends on direction.** The example classifies schema changes: adding a required field is safe in a response and breaking in a request; making a field optional is safe in a request and breaking in a response; removing a field breaks response readers but not request senders.

## Strategy by project type

- **Web product:** unit and component tests for rules and UI states; integration tests for identity, persistence, and payments (against provider sandboxes); a few browser journeys for the critical paths; automated accessibility checks plus keyboard and screen-reader review; performance budgets for Core Web Vitals.
- **Library or SDK:** extensive tests of the public contract across every supported runtime and dependency version; property-based tests for parsing and serialization; tested examples; checks that deprecations and migrations behave as documented; a breaking-change check against the previous release.
- **Data pipeline:** schema and contract checks at every input and output; deterministic transform tests with small fixtures; idempotent replay and backfill tests; bad-record handling (quarantine, not crash); volume tests with production-sized synthetic data; reconciliation of counts and totals.
- **Distributed service:** focused unit tests; integration tests with the real database and broker; consumer-driven or schema contract tests; tests for duplicate, reordered, late, and lost messages; timeout, retry, and overload behavior; controlled load and failure-injection exercises.
- **CLI or batch tool:** argument parsing and exit codes; file-system and network boundaries; cancellation and interrupted work; safe reruns (idempotence); output formats that other tools parse.
- **Mobile app:** unit tests for logic; UI tests on a small device matrix; offline, slow-network, and interrupted-session behavior; upgrade tests from the previous app version with stored data; accessibility checks.

## Anti-patterns

- A global coverage target that drives assertion-free tests, or coverage exclusions added to reach it.
- Retrying failing tests automatically until they pass and reporting the result as green.
- Quarantine without an owner or expiry, which turns into permanent deletion of the test.
- Mocking your own database or the code under test; tests that assert on private calls.
- End-to-end tests for every rule; one slow, flaky suite that everyone reruns.
- Tests that depend on the current time, the network, execution order, or data left by other tests.
- Copies of production data with personal information in fixtures or test databases.
- Disabling or skipping a failing test to merge, without an issue and an owner.

## Security considerations

Test fixtures, snapshots, recorded responses, and logs must not contain real secrets, tokens, or personal data; scan them with the same secret scanner as the code. CI jobs that run tests from untrusted pull requests must not receive production credentials or write access (see [CI and supply chain](../07-devops/ci-and-supply-chain.md)). Test environments that hold masked data still need access controls. Security-relevant behavior (authorization denials, input validation, rate limits) is tested as functional behavior, not only by scanners; see [security testing](../06-security/security-testing.md).

## Performance considerations

Test suite time is a cost paid on every change. Keep unit tests in milliseconds, start shared resources once per run, run tests in parallel, and shard large suites. Larger tests are more likely to be flaky, so moving a check to the smallest level that can catch the bug makes the suite both faster and more reliable. Load and stress tests are separate from functional suites and follow [measuring performance](../11-performance-and-scaling/measuring-performance.md).

## Testing requirements

Code that makes merge decisions (quarantine gates, coverage gates, contract and breaking-change checks, mutation runners) is tested like any production code, including its boundaries: the last valid day of a quarantine, an entry without an owner, a mutation snippet that is missing or ambiguous, and a test run that hangs. The [testing example](../examples/testing/README.md) does this and was itself checked with twenty mutations, all caught.

## AI agent instructions

Before writing tests, read the project's existing test tools, layout, fixtures, and conventions and follow them. Add tests that fail on the old behavior and pass on the new, and run them against the old behavior when practical. Never weaken, skip, delete, or quarantine an existing test to make a change pass; if a test looks wrong or flaky, say so and leave the decision to its owner. Do not add tests that assert nothing or only raise coverage. Report exactly which tests and checks you ran, with results, and which you did not run.

## Verification checklist

- [ ] Risks of the change listed and tests chosen to match, including boundary and negative cases for high-risk areas.
- [ ] Bug fixes include a test that fails on the old code.
- [ ] Each risk tested at the lowest level that can catch it; integration tests use real instances of owned dependencies.
- [ ] Tests are deterministic (clock, randomness, waiting, network, order) and isolated, with cleanup.
- [ ] Test data is synthetic or masked; no secrets or personal data in fixtures.
- [ ] Flaky tests fixed or quarantined with an owner, issue, and expiry of at most 30 days; quarantined tests still run.
- [ ] Contracts checked on both sides; breaking changes checked by direction.
- [ ] Property-based tests for wide input spaces, reproducible in CI, with found failures kept as examples.
- [ ] Changed-line coverage reviewed; no global coverage target driving tests.
- [ ] Mutation testing applied to critical modules; survivors killed or recorded as equivalent.
- [ ] CI stages ordered fast to slow, each within its time budget.

## References

- [Google Testing Blog: Flaky tests at Google and how we mitigate them](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html) (John Micco, 27 May 2016; checked 2026-12-07)
- [Google Testing Blog: Where do our flaky tests come from?](https://testing.googleblog.com/2017/04/where-do-our-flaky-tests-come-from.html) (Jeff Listfield, 17 April 2017; checked 2026-12-07)
- [Google Testing Blog: Code coverage best practices](https://testing.googleblog.com/2020/08/code-coverage-best-practices.html) (Arguelles, Ivanković, and Bender, 7 August 2020; checked 2026-12-07)
- [Hypothesis: configuring test settings](https://hypothesis.readthedocs.io/en/latest/tutorial/settings.html) (documentation for 6.170.32; checked 2026-12-07)
- [Pact documentation: introduction to contract testing](https://docs.pact.io/) (checked 2026-12-07)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)

## Last reviewed

2026-12-07. Sources checked on that date, except the OWASP guide, which is cited for scope without being re-read. Review again when the test tools in the examples change major version or when the CI pipeline adds or removes a stage.
