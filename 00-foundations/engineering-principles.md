---
id: foundations.principles
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Universal engineering principles

These principles guide decisions throughout the library. They do not override explicit requirements, laws, or project-specific architecture. A principle is a decision aid; the applicable standard supplies detailed controls.

## How to read this page

Each principle is either a **Rule** or a **Heuristic**, shown on its **Kind** line with one sentence that a reviewer can check:

- A **Rule** uses MUST or MUST NOT. A change that breaks it is not ready for review or merge. Breaking it needs an exception that names the owner, scope and expiry and is approved by the owner of the linked standard, as a risk acceptance is in [vulnerability management](../06-security/vulnerability-management.md).
- A **Heuristic** uses SHOULD. It is the default when weighing a trade-off. Departing from it is allowed when the pull request or an [architecture decision record](../01-architecture/architecture-decision-records.md) states the reason.

The **Evidence** line links the standard that holds the detailed controls and, where one exists, a tested example that shows the principle holding and failing. A **Decision example** is given for principles where a wrong call has a large production effect; it shows the options, the choice and what to record. The words MUST and SHOULD carry the meanings set out in the [README](../README.md).

| # | Principle | Kind |
| --- | --- | --- |
| 1 | [Correctness before cleverness](#1-correctness-before-cleverness) | Heuristic |
| 2 | [Security by design](#2-security-by-design) | Rule |
| 3 | [Simplicity before unnecessary complexity](#3-simplicity-before-unnecessary-complexity) | Heuristic |
| 4 | [Explicit behavior over implicit assumptions](#4-explicit-behavior-over-implicit-assumptions) | Heuristic |
| 5 | [Maintainability over short-term convenience](#5-maintainability-over-short-term-convenience) | Heuristic |
| 6 | [Reliability over optimistic assumptions](#6-reliability-over-optimistic-assumptions) | Heuristic |
| 7 | [Observability as a first-class requirement](#7-observability-as-a-first-class-requirement) | Heuristic |
| 8 | [Automated testing for critical behavior](#8-automated-testing-for-critical-behavior) | Rule |
| 9 | [Reproducible builds and deployments](#9-reproducible-builds-and-deployments) | Heuristic |
| 10 | [Least privilege everywhere](#10-least-privilege-everywhere) | Rule |
| 11 | [Backward compatibility unless intentionally broken](#11-backward-compatibility-unless-intentionally-broken) | Rule |
| 12 | [Documentation that reflects actual implementation](#12-documentation-that-reflects-actual-implementation) | Rule |
| 13 | [Fail safely and recover gracefully](#13-fail-safely-and-recover-gracefully) | Rule |
| 14 | [Measure before optimizing](#14-measure-before-optimizing) | Heuristic |
| 15 | [Automate repeatable engineering processes](#15-automate-repeatable-engineering-processes) | Heuristic |
| 16 | [Never introduce dependencies without justification](#16-never-introduce-dependencies-without-justification) | Rule |
| 17 | [Never claim something works without verification](#17-never-claim-something-works-without-verification) | Rule |
| 18 | [Never hide errors to make tests pass](#18-never-hide-errors-to-make-tests-pass) | Rule |
| 19 | [Never silently ignore security risks](#19-never-silently-ignore-security-risks) | Rule |
| 20 | [Prefer industry standards over unnecessary custom implementations](#20-prefer-industry-standards-over-unnecessary-custom-implementations) | Heuristic |

## 1. Correctness before cleverness

**Kind:** Heuristic. Changed behaviour SHOULD be the simplest form whose outcomes can be listed and tested.
**Explanation:** Prefer behavior that is straightforward to reason about and prove against requirements.
**Why it matters:** Hidden edge cases and difficult maintenance can outweigh small local gains.
**When it applies:** All behavior, especially parsing, authorization, state transitions, money, and concurrency.
**Good example:** Validate the full request and return a typed result for each defined outcome.
**Bad example:** Encode several business states in magic integers and rely on callers to remember their meaning.
**Common mistakes:** Treating short code as simple; optimizing before measuring.
**Agent enforcement:** Trace the changed behavior through its callers and failure cases; include evidence for edge conditions.
**Evidence:** [error handling](../02-development/error-handling.md); [`tests/test_problem.py`](../examples/error-handling/tests/test_problem.py) maps each expected error to one status, type URI and header set, and every unexpected error to the same generic 500.

## 2. Security by design

**Kind:** Rule. A change that crosses a trust boundary MUST authorize each requested object on the server for the authenticated principal, and MUST NOT trust a role, owner or tenant sent by the client.
**Explanation:** Consider assets, attackers, trust boundaries, and abuse paths while choosing behavior and architecture.
**Why it matters:** Retrofitting security is expensive and may not repair unsafe boundaries.
**When it applies:** Any data flow, identity, dependency, network boundary, or privileged operation.
**Good example:** Authorize the requested object on the server for the authenticated principal.
**Bad example:** Trust a client-supplied role or object owner.
**Common mistakes:** Treating authentication as authorization; assuming internal traffic is trusted.
**Agent enforcement:** Identify changed trust boundaries, sensitive data, and security checks; consult threat modeling when material.
**Evidence:** [authorization](../06-security/authorization.md), [threat modeling](../06-security/threat-modeling.md); in [`tests/test_security.py`](../examples/secure-fastapi/tests/test_security.py), `test_tenant_scope_hides_other_tenant_records` and `test_untrusted_role_tenant_and_unknown_fields_are_rejected`.

## 3. Simplicity before unnecessary complexity

**Kind:** Heuristic. A new component, abstraction or dependency SHOULD answer a stated, current need that the simpler alternative does not meet.
**Explanation:** Choose the least complex design that satisfies current requirements and credible constraints.
**Why it matters:** Every component, abstraction, service, and dependency adds failure and maintenance cost.
**When it applies:** Architecture, abstractions, infrastructure, and framework selection.
**Good example:** Start with a modular application and split a boundary only when ownership or scaling evidence supports it.
**Bad example:** Add distributed services, queues, and caches without a measured need.
**Common mistakes:** Confusing extensibility with speculative layers.
**Agent enforcement:** Explain why each new abstraction or dependency is needed and identify the simpler alternative.
**Evidence:** [architecture principles](../01-architecture/architecture-principles.md), [architecture decision records](../01-architecture/architecture-decision-records.md). There is no tested example: the evidence is the recorded decision (see the decision example).
**Decision example:** A service must send one report each night. The options are a scheduled job in the existing application, or a queue with a separate worker service. Choose the scheduled job: there is one run a day, no fan-out, and the application's deployment and monitoring already exist. Record the rejected option and the signal that reopens the decision, such as a run that approaches its window or a second job type that needs independent scaling.

## 4. Explicit behavior over implicit assumptions

**Kind:** Heuristic. Timeouts, units, defaults, retry classes and side effects SHOULD be stated in code, configuration or the contract, not left to a library default.
**Explanation:** Make important contracts, defaults, failure conditions, and side effects visible.
**Why it matters:** Implicit behavior surprises callers and operators.
**When it applies:** APIs, configuration, persistence, concurrency, and automation.
**Good example:** Require an explicit timeout and document retryable error classes.
**Bad example:** Retry all failures indefinitely using an undocumented library default.
**Common mistakes:** Omitting nullability, units, timezone, or ownership assumptions.
**Agent enforcement:** Surface assumptions in code, docs, configuration, or the handoff; ask when material.
**Evidence:** [timeouts, retries and load balancing](../09-networking/timeouts-retries-and-load-balancing.md); in [`tests/test_timeouts.py`](../examples/networking/tests/test_timeouts.py), `test_a_socket_without_a_timeout_waits_for_as_long_as_the_server_does` and `test_a_per_read_timeout_does_not_bound_a_slow_response` show what an unstated default and a partial timeout leave open.

## 5. Maintainability over short-term convenience

**Kind:** Heuristic. A business rule SHOULD have one source of truth, and a change SHOULD be understandable without its author.
**Explanation:** Optimize for safe change by a future engineer who lacks current context.
**Why it matters:** Software spends much of its life being operated and modified.
**When it applies:** Naming, modularity, dependencies, error paths, and documentation.
**Good example:** Keep one source of truth for business rules and name operations by domain intent.
**Bad example:** Duplicate a rule into separate handlers because it is faster today.
**Common mistakes:** Over-generalizing in the name of reuse.
**Agent enforcement:** Check ownership boundaries, duplication, naming, and whether the implementation is locally understandable.
**Evidence:** [refactoring](../02-development/refactoring.md); in [`tests/test_refactor.py`](../examples/development/tests/test_refactor.py), `test_refactor_matches_every_golden_case` and `test_approved_change_alters_exactly_the_expected_inputs`.

## 6. Reliability over optimistic assumptions

**Kind:** Heuristic. Calls across a network SHOULD have a deadline, bounded retries for transient failures only, and a defined outcome when the result is unknown.
**Explanation:** Design for partial failure, invalid input, timeouts, and recovery.
**Why it matters:** Dependencies and networks fail even when local code is correct.
**When it applies:** External calls, background work, stateful operations, and deployments.
**Good example:** Use bounded retries with jitter only for safe, transient failures and enforce a deadline.
**Bad example:** Retry a non-idempotent payment indefinitely after a timeout.
**Common mistakes:** Retrying overload; returning success before durable work is recorded.
**Agent enforcement:** Identify timeout, retry, duplicate, and recovery semantics for changed operations.
**Evidence:** [timeouts, retries and load balancing](../09-networking/timeouts-retries-and-load-balancing.md), [overload and degradation](../12-reliability-and-sre/overload-and-degradation.md); in [`tests/test_retries.py`](../examples/networking/tests/test_retries.py), `test_a_timed_out_post_is_not_repeated_but_a_timed_out_get_is` and `test_a_retry_budget_caps_extra_load_during_an_outage`.
**Decision example:** A call to a payment provider times out, so the client cannot tell whether the card was charged. Repeating the call without a key risks a double charge; failing the order risks losing a paid one. Send an idempotency key on the first attempt, retry under the same key until the deadline, and after the deadline record the payment as pending and settle it by reconciliation with the provider instead of another attempt. The payments example's [`tests/test_idempotency.py`](../examples/payments/tests/test_idempotency.py) shows a retry under the same key replaying the first result.

## 7. Observability as a first-class requirement

**Kind:** Heuristic. An important workflow SHOULD emit correlated, redacted signals that show its outcome, latency and dependency state.
**Explanation:** Emit enough safe, correlated evidence to understand system state and user impact.
**Why it matters:** Undiagnosable production failures increase recovery time.
**When it applies:** Important workflows, external dependencies, background jobs, and service boundaries.
**Good example:** Record a request identifier, outcome, latency, and dependency status without logging credentials.
**Bad example:** Swallow an exception or log full request bodies containing sensitive data.
**Common mistakes:** Counting logs as observability without actionable metrics or context.
**Agent enforcement:** Consider useful signals and privacy constraints; update instrumentation when behavior changes materially.
**Evidence:** [observability](../04-backend/observability.md); in [`tests/test_propagation.py`](../examples/observability/tests/test_propagation.py), `test_untrusted_caller_gets_a_new_trace_with_a_link`, and [`tests/test_logs.py`](../examples/observability/tests/test_logs.py) for redaction.

## 8. Automated testing for critical behavior

**Kind:** Rule. A change to critical behaviour MUST come with a test that fails when that behaviour breaks.
**Explanation:** Encode expected outcomes and important failure cases in repeatable checks.
**Why it matters:** Manual memory does not reliably protect behavior during change.
**When it applies:** Business invariants, authorization, data transformations, and release-critical paths.
**Good example:** Test that a user cannot read another tenant's record.
**Bad example:** Assert only that a handler returns HTTP 200.
**Common mistakes:** Testing implementation details while missing observable behavior.
**Agent enforcement:** Add or update focused tests for changed critical behavior and report checks actually run.
**Evidence:** [testing strategy](../10-testing-and-quality/testing-strategy.md); in [`tests/test_mutation.py`](../examples/testing/tests/test_mutation.py), `test_weak_tests_miss_the_boundary_and_the_validation` and `test_strong_tests_catch_every_mutation`.

## 9. Reproducible builds and deployments

**Kind:** Heuristic. A release SHOULD be one immutable artifact built from pinned inputs and promoted unchanged between environments.
**Explanation:** Make released artifacts traceable to reviewed source and declared inputs.
**Why it matters:** Reproducibility supports debugging, rollback, and supply-chain integrity.
**When it applies:** Build, dependency, image, and deployment pipelines.
**Good example:** Pin dependency resolution, build once, and promote the same immutable artifact across environments.
**Bad example:** Rebuild different binaries independently in each environment from floating dependencies.
**Common mistakes:** Confusing a lockfile with full build provenance.
**Agent enforcement:** Preserve lockfiles and build definitions; explain unavoidable nondeterminism.
**Evidence:** [CI and supply chain](../07-devops/ci-and-supply-chain.md); in [`tests/test_supply_chain.py`](../examples/infrastructure/tests/test_supply_chain.py), `test_pinned_inputs_and_a_fixed_timestamp_give_the_same_digest_twice` and `test_provenance_names_the_exact_base_image_and_source_revision`.

## 10. Least privilege everywhere

**Kind:** Rule. Each identity MUST have only the access, resource scope and lifetime its task needs; administrator credentials MUST NOT be shared with application runtime or CI.
**Explanation:** Grant each identity only the minimum access, scope, and duration needed.
**Why it matters:** Compromise impact is limited by authority.
**When it applies:** Users, services, agents, CI jobs, cloud roles, and database accounts.
**Good example:** Give a read-only task scoped access to the specific dataset.
**Bad example:** Reuse an administrator credential in application runtime and CI.
**Common mistakes:** Treating network location as authorization.
**Agent enforcement:** Check identity, resource scope, credential exposure, and revocation for changed integrations.
**Evidence:** [authorization](../06-security/authorization.md), [secrets management](../06-security/secrets-management.md); in [`secure_defaults.tftest.hcl`](../examples/infrastructure/terraform/tests/secure_defaults.tftest.hcl), `deploy_role_trusts_one_repository_and_environment` and `deploy_role_has_no_wildcard_actions`.

## 11. Backward compatibility unless intentionally broken

**Kind:** Rule. A change to a published contract MUST be backward compatible, or MUST be an approved breaking change with a migration order and a notice to its consumers.
**Explanation:** Preserve existing contracts unless an approved change plans migration and communication.
**Why it matters:** Uncoordinated breakage disrupts clients, stored data, and deployments.
**When it applies:** Public APIs, events, database schemas, CLI behavior, and shared libraries.
**Good example:** Add an optional field, deploy compatible readers, then migrate writers.
**Bad example:** Rename a required field and deploy consumers and producers at different times.
**Common mistakes:** Calling a breaking change harmless because one local client was updated.
**Agent enforcement:** Identify consumers and migration order; flag incompatible contracts explicitly.
**Evidence:** [API design](../04-backend/api-design.md); in [`tests/test_contract.py`](../examples/testing/tests/test_contract.py), `test_removing_a_field_breaks_only_the_consumers_that_read_it` and `test_compatibility_rules_depend_on_the_direction`.
**Decision example:** A response field `customer_name` is to become `name`. Add `name` beside the old field, move each consumer to it, confirm from consumer contract tests or traffic that nothing reads `customer_name`, then remove it in a release declared as breaking. Direction matters: adding an optional field to a response is compatible, but adding a required field to a request is not, which the contract example's `test_compatibility_rules_depend_on_the_direction` checks.

## 12. Documentation that reflects actual implementation

**Kind:** Rule. Documentation MUST NOT describe behaviour, configuration or commands that the implementation does not have.
**Explanation:** Keep operational and user guidance aligned with shipped behavior.
**Why it matters:** Stale instructions create incidents and false confidence.
**When it applies:** Changed behavior, configuration, APIs, support, and security controls.
**Good example:** Update the runbook with the deployed health check and tested recovery steps.
**Bad example:** Document an environment variable that the program never reads.
**Common mistakes:** Updating examples while leaving defaults and failure behavior stale.
**Agent enforcement:** Find affected docs and verify claims against code or commands.
**Evidence:** [documentation standard](../02-development/documentation-standard.md); `python scripts/doc_report.py` fails when an example README names an npm script or a file that does not exist, and runs in CI.

## 13. Fail safely and recover gracefully

**Kind:** Rule. When a check cannot reach a decision, the system MUST refuse rather than grant, and MUST NOT report partial work as success.
**Explanation:** On uncertainty or failure, protect data and authority, give an actionable error, and preserve a recovery path.
**Why it matters:** Partial failures can corrupt state or expose protected resources.
**When it applies:** Validation, authorization, transactions, and dependency failure.
**Good example:** Reject an invalid privileged request and record a safe audit event.
**Bad example:** Fall back to anonymous administrator access when identity validation fails.
**Common mistakes:** Returning success after partial completion without a durable status.
**Agent enforcement:** Inspect partial effects, cleanup, idempotency, and recovery behavior.
**Evidence:** [error handling](../02-development/error-handling.md); in [`tests/test_operations.py`](../examples/error-handling/tests/test_operations.py), `test_an_unavailable_policy_store_denies_with_a_retryable_error` and `test_a_failed_transfer_changes_nothing`.
**Decision example:** The policy service that approves refunds is unavailable. Granting the refund keeps users moving but lets anyone take money during an outage; refusing it delays refunds. Refuse with a retryable 503 and keep the request so it can be retried, because a delay can be fixed and a wrong refund often cannot. The error-handling example's `test_the_fail_open_version_allows_when_the_check_breaks` shows the failure the rule prevents.

## 14. Measure before optimizing

**Kind:** Heuristic. A change made for performance SHOULD state its target and show a representative measurement before and after.
**Explanation:** Use representative measurements and a stated performance objective before adding complexity.
**Why it matters:** Intuition often selects the wrong bottleneck.
**When it applies:** Caching, concurrency, database tuning, and memory or CPU work.
**Good example:** Profile production-like workload, state the latency target, then compare before and after.
**Bad example:** Add a cache that creates stale reads without evidence of a database bottleneck.
**Common mistakes:** Benchmarking a micro-operation unrelated to user latency.
**Agent enforcement:** State the measured constraint and validation method for performance changes.
**Evidence:** [measuring performance](../11-performance-and-scaling/measuring-performance.md); in [`tests/test_loadgen.py`](../examples/performance/tests/test_loadgen.py), `test_measuring_from_the_send_time_hides_a_one_second_stall`; [`tests/budgets.test.mjs`](../examples/frontend-performance/tests/budgets.test.mjs) for page budgets.
**Decision example:** Users report a slow search page. State the target first (for example, 95th percentile under 300 ms at the expected peak rate), then measure with a load generator that times each request from its scheduled start, so a stall is not hidden. If the database query takes most of the time, fix the query or index before adding a cache. Add a cache only if the target is still missed, and state how stale its results may be.

## 15. Automate repeatable engineering processes

**Kind:** Heuristic. A check that is repeated, stable and easy to get wrong SHOULD be automated and run the same way locally and in CI.
**Explanation:** Turn stable, frequent, error-prone checks into reproducible automation.
**Why it matters:** Automation reduces inconsistent human effort and improves feedback.
**When it applies:** Formatting, validation, builds, migrations, release, and recovery.
**Good example:** Run the same versioned checks locally and in CI.
**Bad example:** Depend on an undocumented manual production edit.
**Common mistakes:** Automating an unstable process before defining ownership and failure handling.
**Agent enforcement:** Prefer existing project automation; make new automation observable, bounded, and documented.
**Evidence:** [CI and supply chain](../07-devops/ci-and-supply-chain.md); the repository's [Validate workflow](../.github/workflows/validate.yml) runs the same commands as the example READMEs.

## 16. Never introduce dependencies without justification

**Kind:** Rule. A new dependency MUST have a recorded purpose, alternative considered, maintenance signal, licence and security check.
**Explanation:** Evaluate value, risk, maintenance, license, provenance, and alternatives before adding a package or service.
**Why it matters:** Dependencies expand the attack surface and upgrade burden.
**When it applies:** Runtime, build, test, and infrastructure dependencies.
**Good example:** Add a maintained library for a complex security primitive after checking its provenance and support.
**Bad example:** Add a large package for a trivial helper without evaluating native capabilities.
**Common mistakes:** Treating popularity as a security review.
**Agent enforcement:** Report purpose, scope, maintenance signal, license and security checks where available.
**Evidence:** [vulnerability management](../06-security/vulnerability-management.md), [CI and supply chain](../07-devops/ci-and-supply-chain.md); examples commit lock files, and CI runs `npm audit` or `pip-audit` against them.

## 17. Never claim something works without verification

**Kind:** Rule. A claim that something works MUST name the check that was run and its result, and MUST say which checks were not run.
**Explanation:** Tie every success claim to observed evidence.
**Why it matters:** Unsupported claims mislead reviewers and operators.
**When it applies:** Tests, builds, deployment, compatibility, and security controls.
**Good example:** State the exact focused check that passed and the broader checks not run.
**Bad example:** Claim production readiness because the code compiles.
**Common mistakes:** Inferring runtime behavior from a successful static check.
**Agent enforcement:** Record commands and outcomes accurately; distinguish run, passed, failed, and not run.
**Evidence:** [validation and self-assessment](../18-reference/validation-and-self-assessment.md), [universal agent protocol](../15-ai-agent-protocols/universal-agent-protocol.md); each revised page's Evidence section records the commands run and the deliberate bugs its tests caught.

## 18. Never hide errors to make tests pass

**Kind:** Rule. Code, tests and configuration MUST NOT suppress an error to make a check pass; a narrow, documented catch or a quarantine with an owner and expiry is the only exception.
**Explanation:** Repair causes or make intentional behavior explicit; do not suppress failures without a justified boundary.
**Why it matters:** Hidden errors mask defects and weaken future signals.
**When it applies:** Exception handling, mocks, tests, lint suppression, and retries.
**Good example:** Narrowly catch a documented optional lookup failure and expose a metric.
**Bad example:** Catch every exception and return an empty object so the test succeeds.
**Common mistakes:** Broad skips, swallowed errors, and flaky-test quarantine without an owner.
**Agent enforcement:** Review changed suppressions and catches; justify scope and observable handling.
**Evidence:** [testing strategy](../10-testing-and-quality/testing-strategy.md), [error handling](../02-development/error-handling.md); `test_an_expired_or_ownerless_quarantine_blocks_again` in [`tests/test_flaky.py`](../examples/testing/tests/test_flaky.py) and `test_catching_base_exception_swallows_cancellation` in [`tests/test_boundary.py`](../examples/error-handling/tests/test_boundary.py).

## 19. Never silently ignore security risks

**Kind:** Rule. An identified security risk MUST be recorded with severity, affected assets and owner, and MUST be fixed or covered by an approved, time-bounded acceptance.
**Explanation:** Record identified risks, severity, affected assets, mitigation, and owner.
**Why it matters:** An undocumented risk cannot be reviewed or consciously accepted.
**When it applies:** Vulnerabilities, exposed data, insecure defaults, and threat-model findings.
**Good example:** Block release on an exploitable critical issue or document an approved, time-bounded exception.
**Bad example:** Omit a known vulnerability from the handoff because remediation is inconvenient.
**Common mistakes:** Treating absence of scanner findings as absence of risk.
**Agent enforcement:** Surface security findings and their evidence; do not downgrade or waive them without authority.
**Evidence:** [vulnerability management](../06-security/vulnerability-management.md); in [`tests/test_deadlines.py`](../examples/vulnerability-triage/tests/test_deadlines.py), `test_a_valid_acceptance_pauses_the_deadline_until_it_expires` and `test_incomplete_acceptances_are_refused_and_pause_nothing`.

## 20. Prefer industry standards over unnecessary custom implementations

**Kind:** Heuristic. Cryptography, identity, serialization and network protocols SHOULD use a maintained standard and implementation; a custom design needs a written reason.
**Explanation:** Use established, maintained protocols and primitives when they fit requirements.
**Why it matters:** Standards benefit from broader review and interoperability.
**When it applies:** Cryptography, identity, serialization, networking, and API contracts.
**Good example:** Use a maintained TLS and OAuth/OIDC implementation with supported settings.
**Bad example:** Design a bespoke password hashing or token protocol.
**Common mistakes:** Assuming every standard fits all constraints without checking profiles and threat models.
**Agent enforcement:** Name the standard and implementation; justify deviations and verify current guidance.
**Evidence:** [security baseline](../06-security/security-baseline.md), which lists custom token or password cryptography as an anti-pattern; [`tests/test_identifiers.py`](../examples/payments/tests/test_identifiers.py) checks IBANs with the ISO 13616 mod 97 rule and [`tests/test_tls.py`](../examples/networking/tests/test_tls.py) uses the standard library's TLS.

## Evidence

`python scripts/doc_report.py` checks this page's structure in CI: twenty numbered principles; each with a Kind line that is Rule or Heuristic and uses MUST for a Rule and SHOULD for a Heuristic, never both; an Evidence line with at least one link; and a summary table that matches the principles' titles and kinds. `python scripts/validate_repository.py` checks that every link resolves. The tests named on the Evidence lines run in the CI jobs for their examples. Deliberate bugs in the checker and the page (a principle without a Kind line, a Rule that says SHOULD, a table row with the wrong kind, a missing principle) were each caught by a test in `scripts/tests/test_doc_report.py` when the check was written.

## References

See [authoritative sources](../18-reference/authoritative-sources.md).

## Last reviewed

2026-12-08
