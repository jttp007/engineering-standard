---
id: foundations.principles-evidence
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-10
next_review: 2027-06-10
---
# Evidence for the universal engineering principles

Supporting detail for [the principles](engineering-principles.md): for each principle, the standard that holds its controls, tests in this repository's examples that show it holding and failing, and for five principles a worked decision. Read this page when you need to justify or challenge a principle; agents do not need it for ordinary work.

## 1. Correctness before cleverness

**Evidence:** [error handling](../02-development/error-handling.md); [`tests/test_problem.py`](../examples/error-handling/tests/test_problem.py) maps each expected error to one status, type URI and header set, and every unexpected error to the same generic 500.

## 2. Security by design

**Evidence:** [authorization](../06-security/authorization.md), [threat modeling](../06-security/threat-modeling.md); in [`tests/test_security.py`](../examples/secure-fastapi/tests/test_security.py), `test_tenant_scope_hides_other_tenant_records` and `test_untrusted_role_tenant_and_unknown_fields_are_rejected`.

## 3. Simplicity before unnecessary complexity

**Evidence:** [architecture principles](../01-architecture/architecture-principles.md), [architecture decision records](../01-architecture/architecture-decision-records.md). There is no tested example: the evidence is the recorded decision (see the decision example).

**Decision example:** A service must send one report each night. The options are a scheduled job in the existing application, or a queue with a separate worker service. Choose the scheduled job: there is one run a day, no fan-out, and the application's deployment and monitoring already exist. Record the rejected option and the signal that reopens the decision, such as a run that approaches its window or a second job type that needs independent scaling.

## 4. Explicit behavior over implicit assumptions

**Evidence:** [timeouts, retries and load balancing](../09-networking/timeouts-retries-and-load-balancing.md); in [`tests/test_timeouts.py`](../examples/networking/tests/test_timeouts.py), `test_a_socket_without_a_timeout_waits_for_as_long_as_the_server_does` and `test_a_per_read_timeout_does_not_bound_a_slow_response` show what an unstated default and a partial timeout leave open.

## 5. Maintainability over short-term convenience

**Evidence:** [refactoring](../02-development/refactoring.md); in [`tests/test_refactor.py`](../examples/development/tests/test_refactor.py), `test_refactor_matches_every_golden_case` and `test_approved_change_alters_exactly_the_expected_inputs`.

## 6. Reliability over optimistic assumptions

**Evidence:** [timeouts, retries and load balancing](../09-networking/timeouts-retries-and-load-balancing.md), [overload and degradation](../12-reliability-and-sre/overload-and-degradation.md); in [`tests/test_retries.py`](../examples/networking/tests/test_retries.py), `test_a_timed_out_post_is_not_repeated_but_a_timed_out_get_is` and `test_a_retry_budget_caps_extra_load_during_an_outage`.

**Decision example:** A call to a payment provider times out, so the client cannot tell whether the card was charged. Repeating the call without a key risks a double charge; failing the order risks losing a paid one. Send an idempotency key on the first attempt, retry under the same key until the deadline, and after the deadline record the payment as pending and settle it by reconciliation with the provider instead of another attempt. The payments example's [`tests/test_idempotency.py`](../examples/payments/tests/test_idempotency.py) shows a retry under the same key replaying the first result.

## 7. Observability as a first-class requirement

**Evidence:** [observability](../04-backend/observability.md); in [`tests/test_propagation.py`](../examples/observability/tests/test_propagation.py), `test_untrusted_caller_gets_a_new_trace_with_a_link`, and [`tests/test_logs.py`](../examples/observability/tests/test_logs.py) for redaction.

## 8. Automated testing for critical behavior

**Evidence:** [testing strategy](../10-testing-and-quality/testing-strategy.md); in [`tests/test_mutation.py`](../examples/testing/tests/test_mutation.py), `test_weak_tests_miss_the_boundary_and_the_validation` and `test_strong_tests_catch_every_mutation`.

## 9. Reproducible builds and deployments

**Evidence:** [CI and supply chain](../07-devops/ci-and-supply-chain.md); in [`tests/test_supply_chain.py`](../examples/infrastructure/tests/test_supply_chain.py), `test_pinned_inputs_and_a_fixed_timestamp_give_the_same_digest_twice` and `test_provenance_names_the_exact_base_image_and_source_revision`.

## 10. Least privilege everywhere

**Evidence:** [authorization](../06-security/authorization.md), [secrets management](../06-security/secrets-management.md); in [`secure_defaults.tftest.hcl`](../examples/infrastructure/terraform/tests/secure_defaults.tftest.hcl), `deploy_role_trusts_one_repository_and_environment` and `deploy_role_has_no_wildcard_actions`.

## 11. Backward compatibility unless intentionally broken

**Evidence:** [API design](../04-backend/api-design.md); in [`tests/test_contract.py`](../examples/testing/tests/test_contract.py), `test_removing_a_field_breaks_only_the_consumers_that_read_it` and `test_compatibility_rules_depend_on_the_direction`.

**Decision example:** A response field `customer_name` is to become `name`. Add `name` beside the old field, move each consumer to it, confirm from consumer contract tests or traffic that nothing reads `customer_name`, then remove it in a release declared as breaking. Direction matters: adding an optional field to a response is compatible, but adding a required field to a request is not, which the contract example's `test_compatibility_rules_depend_on_the_direction` checks.

## 12. Documentation that reflects actual implementation

**Evidence:** [documentation standard](../02-development/documentation-standard.md); `python scripts/doc_report.py` fails when an example README names an npm script or a file that does not exist, and runs in CI.

## 13. Fail safely and recover gracefully

**Evidence:** [error handling](../02-development/error-handling.md); in [`tests/test_operations.py`](../examples/error-handling/tests/test_operations.py), `test_an_unavailable_policy_store_denies_with_a_retryable_error` and `test_a_failed_transfer_changes_nothing`.

**Decision example:** The policy service that approves refunds is unavailable. Granting the refund keeps users moving but lets anyone take money during an outage; refusing it delays refunds. Refuse with a retryable 503 and keep the request so it can be retried, because a delay can be fixed and a wrong refund often cannot. The error-handling example's `test_the_fail_open_version_allows_when_the_check_breaks` shows the failure the rule prevents.

## 14. Measure before optimizing

**Evidence:** [measuring performance](../11-performance-and-scaling/measuring-performance.md); in [`tests/test_loadgen.py`](../examples/performance/tests/test_loadgen.py), `test_measuring_from_the_send_time_hides_a_one_second_stall`; [`tests/budgets.test.mjs`](../examples/frontend-performance/tests/budgets.test.mjs) for page budgets.

**Decision example:** Users report a slow search page. State the target first (for example, 95th percentile under 300 ms at the expected peak rate), then measure with a load generator that times each request from its scheduled start, so a stall is not hidden. If the database query takes most of the time, fix the query or index before adding a cache. Add a cache only if the target is still missed, and state how stale its results may be.

## 15. Automate repeatable engineering processes

**Evidence:** [CI and supply chain](../07-devops/ci-and-supply-chain.md); the repository's [Validate workflow](../.github/workflows/validate.yml) runs the same commands as the example READMEs.

## 16. Never introduce dependencies without justification

**Evidence:** [vulnerability management](../06-security/vulnerability-management.md), [CI and supply chain](../07-devops/ci-and-supply-chain.md); examples commit lock files, and CI runs `npm audit` or `pip-audit` against them.

## 17. Never claim something works without verification

**Evidence:** [validation and self-assessment](../18-reference/validation-and-self-assessment.md), [universal agent protocol](../15-ai-agent-protocols/universal-agent-protocol.md); each revised page's Evidence section records the commands run and the deliberate bugs its tests caught.

## 18. Never hide errors to make tests pass

**Evidence:** [testing strategy](../10-testing-and-quality/testing-strategy.md), [error handling](../02-development/error-handling.md); `test_an_expired_or_ownerless_quarantine_blocks_again` in [`tests/test_flaky.py`](../examples/testing/tests/test_flaky.py) and `test_catching_base_exception_swallows_cancellation` in [`tests/test_boundary.py`](../examples/error-handling/tests/test_boundary.py).

## 19. Never silently ignore security risks

**Evidence:** [vulnerability management](../06-security/vulnerability-management.md); in [`tests/test_deadlines.py`](../examples/vulnerability-triage/tests/test_deadlines.py), `test_a_valid_acceptance_pauses_the_deadline_until_it_expires` and `test_incomplete_acceptances_are_refused_and_pause_nothing`.

## 20. Prefer industry standards over unnecessary custom implementations

**Evidence:** [security baseline](../06-security/security-baseline.md), which lists custom token or password cryptography as an anti-pattern; [`tests/test_identifiers.py`](../examples/payments/tests/test_identifiers.py) checks IBANs with the ISO 13616 mod 97 rule and [`tests/test_tls.py`](../examples/networking/tests/test_tls.py) uses the standard library's TLS.

## References

See [authoritative sources](../18-reference/authoritative-sources.md).

## Last reviewed

2026-12-10
