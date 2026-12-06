---
id: foundations.principles
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Universal engineering principles

These principles guide decisions throughout the library. They do not override explicit requirements, laws, or project-specific architecture. A principle is a decision aid; the applicable standard supplies detailed controls.

## 1. Correctness before cleverness

**Explanation:** Prefer behavior that is straightforward to reason about and prove against requirements.
**Why it matters:** Hidden edge cases and difficult maintenance can outweigh small local gains.
**When it applies:** All behavior, especially parsing, authorization, state transitions, money, and concurrency.
**Good example:** Validate the full request and return a typed result for each defined outcome.
**Bad example:** Encode several business states in magic integers and rely on callers to remember their meaning.
**Common mistakes:** Treating short code as simple; optimizing before measuring.
**Agent enforcement:** Trace the changed behavior through its callers and failure cases; include evidence for edge conditions.

## 2. Security by design

**Explanation:** Consider assets, attackers, trust boundaries, and abuse paths while choosing behavior and architecture.
**Why it matters:** Retrofitting security is expensive and may not repair unsafe boundaries.
**When it applies:** Any data flow, identity, dependency, network boundary, or privileged operation.
**Good example:** Authorize the requested object on the server for the authenticated principal.
**Bad example:** Trust a client-supplied role or object owner.
**Common mistakes:** Treating authentication as authorization; assuming internal traffic is trusted.
**Agent enforcement:** Identify changed trust boundaries, sensitive data, and security checks; consult threat modeling when material.

## 3. Simplicity before unnecessary complexity

**Explanation:** Choose the least complex design that satisfies current requirements and credible constraints.
**Why it matters:** Every component, abstraction, service, and dependency adds failure and maintenance cost.
**When it applies:** Architecture, abstractions, infrastructure, and framework selection.
**Good example:** Start with a modular application and split a boundary only when ownership or scaling evidence supports it.
**Bad example:** Add distributed services, queues, and caches without a measured need.
**Common mistakes:** Confusing extensibility with speculative layers.
**Agent enforcement:** Explain why each new abstraction or dependency is needed and identify the simpler alternative.

## 4. Explicit behavior over implicit assumptions

**Explanation:** Make important contracts, defaults, failure conditions, and side effects visible.
**Why it matters:** Implicit behavior surprises callers and operators.
**When it applies:** APIs, configuration, persistence, concurrency, and automation.
**Good example:** Require an explicit timeout and document retryable error classes.
**Bad example:** Retry all failures indefinitely using an undocumented library default.
**Common mistakes:** Omitting nullability, units, timezone, or ownership assumptions.
**Agent enforcement:** Surface assumptions in code, docs, configuration, or the handoff; ask when material.

## 5. Maintainability over short-term convenience

**Explanation:** Optimize for safe change by a future engineer who lacks current context.
**Why it matters:** Software spends much of its life being operated and modified.
**When it applies:** Naming, modularity, dependencies, error paths, and documentation.
**Good example:** Keep one source of truth for business rules and name operations by domain intent.
**Bad example:** Duplicate a rule into separate handlers because it is faster today.
**Common mistakes:** Over-generalizing in the name of reuse.
**Agent enforcement:** Check ownership boundaries, duplication, naming, and whether the implementation is locally understandable.

## 6. Reliability over optimistic assumptions

**Explanation:** Design for partial failure, invalid input, timeouts, and recovery.
**Why it matters:** Dependencies and networks fail even when local code is correct.
**When it applies:** External calls, background work, stateful operations, and deployments.
**Good example:** Use bounded retries with jitter only for safe, transient failures and enforce a deadline.
**Bad example:** Retry a non-idempotent payment indefinitely after a timeout.
**Common mistakes:** Retrying overload; returning success before durable work is recorded.
**Agent enforcement:** Identify timeout, retry, duplicate, and recovery semantics for changed operations.

## 7. Observability as a first-class requirement

**Explanation:** Emit enough safe, correlated evidence to understand system state and user impact.
**Why it matters:** Undiagnosable production failures increase recovery time.
**When it applies:** Important workflows, external dependencies, background jobs, and service boundaries.
**Good example:** Record a request identifier, outcome, latency, and dependency status without logging credentials.
**Bad example:** Swallow an exception or log full request bodies containing sensitive data.
**Common mistakes:** Counting logs as observability without actionable metrics or context.
**Agent enforcement:** Consider useful signals and privacy constraints; update instrumentation when behavior changes materially.

## 8. Automated testing for critical behavior

**Explanation:** Encode expected outcomes and important failure cases in repeatable checks.
**Why it matters:** Manual memory does not reliably protect behavior during change.
**When it applies:** Business invariants, authorization, data transformations, and release-critical paths.
**Good example:** Test that a user cannot read another tenant's record.
**Bad example:** Assert only that a handler returns HTTP 200.
**Common mistakes:** Testing implementation details while missing observable behavior.
**Agent enforcement:** Add or update focused tests for changed critical behavior and report checks actually run.

## 9. Reproducible builds and deployments

**Explanation:** Make released artifacts traceable to reviewed source and declared inputs.
**Why it matters:** Reproducibility supports debugging, rollback, and supply-chain integrity.
**When it applies:** Build, dependency, image, and deployment pipelines.
**Good example:** Pin dependency resolution, build once, and promote the same immutable artifact across environments.
**Bad example:** Rebuild different binaries independently in each environment from floating dependencies.
**Common mistakes:** Confusing a lockfile with full build provenance.
**Agent enforcement:** Preserve lockfiles and build definitions; explain unavoidable nondeterminism.

## 10. Least privilege everywhere

**Explanation:** Grant each identity only the minimum access, scope, and duration needed.
**Why it matters:** Compromise impact is limited by authority.
**When it applies:** Users, services, agents, CI jobs, cloud roles, and database accounts.
**Good example:** Give a read-only task scoped access to the specific dataset.
**Bad example:** Reuse an administrator credential in application runtime and CI.
**Common mistakes:** Treating network location as authorization.
**Agent enforcement:** Check identity, resource scope, credential exposure, and revocation for changed integrations.

## 11. Backward compatibility unless intentionally broken

**Explanation:** Preserve existing contracts unless an approved change plans migration and communication.
**Why it matters:** Uncoordinated breakage disrupts clients, stored data, and deployments.
**When it applies:** Public APIs, events, database schemas, CLI behavior, and shared libraries.
**Good example:** Add an optional field, deploy compatible readers, then migrate writers.
**Bad example:** Rename a required field and deploy consumers and producers at different times.
**Common mistakes:** Calling a breaking change harmless because one local client was updated.
**Agent enforcement:** Identify consumers and migration order; flag incompatible contracts explicitly.

## 12. Documentation that reflects actual implementation

**Explanation:** Keep operational and user guidance aligned with shipped behavior.
**Why it matters:** Stale instructions create incidents and false confidence.
**When it applies:** Changed behavior, configuration, APIs, support, and security controls.
**Good example:** Update the runbook with the deployed health check and tested recovery steps.
**Bad example:** Document an environment variable that the program never reads.
**Common mistakes:** Updating examples while leaving defaults and failure behavior stale.
**Agent enforcement:** Find affected docs and verify claims against code or commands.

## 13. Fail safely and recover gracefully

**Explanation:** On uncertainty or failure, protect data and authority, give an actionable error, and preserve a recovery path.
**Why it matters:** Partial failures can corrupt state or expose protected resources.
**When it applies:** Validation, authorization, transactions, and dependency failure.
**Good example:** Reject an invalid privileged request and record a safe audit event.
**Bad example:** Fall back to anonymous administrator access when identity validation fails.
**Common mistakes:** Returning success after partial completion without a durable status.
**Agent enforcement:** Inspect partial effects, cleanup, idempotency, and recovery behavior.

## 14. Measure before optimizing

**Explanation:** Use representative measurements and a stated performance objective before adding complexity.
**Why it matters:** Intuition often selects the wrong bottleneck.
**When it applies:** Caching, concurrency, database tuning, and memory or CPU work.
**Good example:** Profile production-like workload, state the latency target, then compare before and after.
**Bad example:** Add a cache that creates stale reads without evidence of a database bottleneck.
**Common mistakes:** Benchmarking a micro-operation unrelated to user latency.
**Agent enforcement:** State the measured constraint and validation method for performance changes.

## 15. Automate repeatable engineering processes

**Explanation:** Turn stable, frequent, error-prone checks into reproducible automation.
**Why it matters:** Automation reduces inconsistent human effort and improves feedback.
**When it applies:** Formatting, validation, builds, migrations, release, and recovery.
**Good example:** Run the same versioned checks locally and in CI.
**Bad example:** Depend on an undocumented manual production edit.
**Common mistakes:** Automating an unstable process before defining ownership and failure handling.
**Agent enforcement:** Prefer existing project automation; make new automation observable, bounded, and documented.

## 16. Never introduce dependencies without justification

**Explanation:** Evaluate value, risk, maintenance, license, provenance, and alternatives before adding a package or service.
**Why it matters:** Dependencies expand the attack surface and upgrade burden.
**When it applies:** Runtime, build, test, and infrastructure dependencies.
**Good example:** Add a maintained library for a complex security primitive after checking its provenance and support.
**Bad example:** Add a large package for a trivial helper without evaluating native capabilities.
**Common mistakes:** Treating popularity as a security review.
**Agent enforcement:** Report purpose, scope, maintenance signal, license and security checks where available.

## 17. Never claim something works without verification

**Explanation:** Tie every success claim to observed evidence.
**Why it matters:** Unsupported claims mislead reviewers and operators.
**When it applies:** Tests, builds, deployment, compatibility, and security controls.
**Good example:** State the exact focused check that passed and the broader checks not run.
**Bad example:** Claim production readiness because the code compiles.
**Common mistakes:** Inferring runtime behavior from a successful static check.
**Agent enforcement:** Record commands and outcomes accurately; distinguish run, passed, failed, and not run.

## 18. Never hide errors to make tests pass

**Explanation:** Repair causes or make intentional behavior explicit; do not suppress failures without a justified boundary.
**Why it matters:** Hidden errors mask defects and weaken future signals.
**When it applies:** Exception handling, mocks, tests, lint suppression, and retries.
**Good example:** Narrowly catch a documented optional lookup failure and expose a metric.
**Bad example:** Catch every exception and return an empty object so the test succeeds.
**Common mistakes:** Broad skips, swallowed errors, and flaky-test quarantine without an owner.
**Agent enforcement:** Review changed suppressions and catches; justify scope and observable handling.

## 19. Never silently ignore security risks

**Explanation:** Record identified risks, severity, affected assets, mitigation, and owner.
**Why it matters:** An undocumented risk cannot be reviewed or consciously accepted.
**When it applies:** Vulnerabilities, exposed data, insecure defaults, and threat-model findings.
**Good example:** Block release on an exploitable critical issue or document an approved, time-bounded exception.
**Bad example:** Omit a known vulnerability from the handoff because remediation is inconvenient.
**Common mistakes:** Treating absence of scanner findings as absence of risk.
**Agent enforcement:** Surface security findings and their evidence; do not downgrade or waive them without authority.

## 20. Prefer industry standards over unnecessary custom implementations

**Explanation:** Use established, maintained protocols and primitives when they fit requirements.
**Why it matters:** Standards benefit from broader review and interoperability.
**When it applies:** Cryptography, identity, serialization, networking, and API contracts.
**Good example:** Use a maintained TLS and OAuth/OIDC implementation with supported settings.
**Bad example:** Design a bespoke password hashing or token protocol.
**Common mistakes:** Assuming every standard fits all constraints without checking profiles and threat models.
**Agent enforcement:** Name the standard and implementation; justify deviations and verify current guidance.

## References

See [authoritative sources](../18-reference/authoritative-sources.md).

## Last reviewed

2026-12-05
