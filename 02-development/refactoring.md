---
id: development.refactoring
status: draft
owner: Development Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Refactoring

## Objective

Improve the internal design of code without changing its externally observable behaviour, prove that with evidence, and keep any intended behaviour change separate, small, and approved.

## Scope

Applies to restructuring code of any size: renames and extractions, replacing conditionals with data, moving modules, replacing a library, and rewriting a component behind an existing interface. Related pages: [testing strategy](../10-testing-and-quality/testing-strategy.md) for test types and mutation testing, [git and change management](../13-git-and-workflows/git-and-change-management.md) for commits and review, [release and rollback](../07-devops/release-and-rollback.md) for feature flags and staged rollout, and [type safety](type-safety.md) for making a refactor checkable.

## Current context (checked 2026-12-07)

- **The definition has not changed.** Refactoring.com defines refactoring as "a disciplined technique for restructuring an existing body of code, altering its internal structure without changing its external behavior", whose "heart is a series of small behavior preserving transformations", with the system "kept fully working after each refactoring".
- **Production comparison has known limits.** GitHub's Scientist library, the common model for shadow comparison, runs the existing code (the control) and the new code (the candidate), returns the control's result, rescues and records the candidate's exceptions, and randomizes the order in which they run. Its documentation warns that it "is only safe for wrapping methods that aren't changing data", and suggests writing to both old and new systems and comparing at read time for write paths.
- **AI-assisted changes are larger.** Coding agents can restructure many files in one step; the same rules apply, and the evidence requirement matters more because a reviewer cannot check a large mechanical diff by reading alone.

## Engineering principles

- **Behaviour first, structure second.** Before changing structure, record what the code does now, including its quirks.
- **One reason per change.** A change either restructures or changes behaviour, never both, so that a reviewer and a bisect can tell them apart.
- **Quirks are behaviour.** Callers may depend on odd results; changing them is a behaviour change, even when it looks like a fix.
- **Evidence over confidence.** Golden files, equivalence tests, mutation testing, and production comparison replace "it looks the same".

## Requirements

### Establish a baseline

- Before restructuring, make sure tests cover the behaviour you will touch. Where they do not, add characterization tests that record what the code does now (not what it should do), including boundary values, unusual spellings, empty and missing input, and special values such as NaN, infinity, and negative zero.
- Store characterization results in reviewed golden files, generated from the old code before the change, with one case per line so diffs are readable. Regenerate them only with a documented command, and review the diff like code.
- For pure functions, add a seeded randomized equivalence test that compares old and new on many inputs, including edge values. Compare exactly unless the contract allows tolerance.
- If the code has no tests and cannot be characterized reasonably, say so in the change description and reduce the size of each step.

### Make small, reviewable steps

- Change structure in small steps that each keep the system working and the tests passing. Run the tests after each step.
- Preserve public APIs, serialized formats, error types and codes, side effects and their order, log event names, metric names, and timing guarantees, unless the change is an approved behaviour change.
- Preserve the order of floating-point operations where results are compared exactly or rounded, or prove equivalence with tests.
- Use the type checker and automated refactoring tools (rename, extract, move) where available; they keep references consistent.

### Separate behaviour changes

- Put each intended behaviour change in its own commit or pull request, after the structural change, with a test that lists exactly which inputs change and how.
- Get approval from the owner of the behaviour for any change that callers can observe, including fixing a quirk.
- If a refactor reveals a bug, do not fix it in the same change. Record it and fix it separately, unless it is a security issue that cannot wait; then say so explicitly.

### Large and risky changes

- For changes too large for one step, use branch by abstraction or a strangler approach: put an interface in front of the old code, add the new implementation behind it, move callers gradually, then remove the old code.
- For read-only paths with high risk, compare in production: run the candidate beside the current code on a sample of calls, return the current result, record mismatches and candidate errors with a bound, apply a timeout, and keep personal data out of what is recorded. Do not shadow code that writes data; for write paths, write to both and compare at read time, or compare offline.
- Put a feature flag or configuration switch in front of the switch-over, with a tested rollback.
- Give every temporary mechanism (flag, shim, shadow comparison, compatibility layer) an owner and removal criteria, and remove it when the criteria are met.

### Check the result

- Run the full test suite, type checker, and linters after the refactor.
- For important logic, run mutation testing on the refactored code. A mutation that no input can detect points at code that does nothing and can be removed.
- Compare performance on a representative benchmark when the code is on a hot path.

## Recommended practices

- Write the plan in the change description: the behaviour to preserve, the evidence, the steps, and the rollback.
- Prefer table-driven code for business rules with many cases; data is easier to review than branches.
- Keep each commit buildable, so that `git bisect` works across the refactor.
- Delete dead code once usage data or a search shows it is unused; keep deprecated public APIs until their deprecation period ends.

## Implementation examples

The tested [development example](../examples/development/README.md) refactors a legacy shipping-cost function. The legacy code has three quirks: lower-case `pa` is domestic but lower-case `us` is international, and a 5 kg international parcel already pays a 2.00 surcharge. A golden file recorded 128 results (8 weights, 8 country spellings, express or not) from the legacy code before the refactor:

```json
[
 {"weight_kg": 0.0, "country": "PA", "express": false, "cost": 5.0},
 {"weight_kg": 0.0, "country": "PA", "express": true, "cost": 10.0},
 ...
]
```

The refactor replaced branches with a zone table and kept the quirks as data:

```python
DOMESTIC = Zone(5.0, 1.5, 0.0)
NORTH_AMERICA = Zone(12.0, 3.0, 0.0)
INTERNATIONAL = Zone(25.0, 4.0, 2.0)

# Case-sensitive on purpose: the legacy code treats "pa" as domestic and "us" as
# international, and existing callers may rely on it.
_ZONES = {"PA": DOMESTIC, "pa": DOMESTIC, "US": NORTH_AMERICA, "CA": NORTH_AMERICA, "MX": NORTH_AMERICA}
```

The evidence: all 128 golden cases, named tests for each quirk, 20,000 seeded random inputs with edge values, and NaN and infinite weights give the same result as the legacy code. Mutation testing then improved the design. A first version had a per-zone flag for whether the surcharge started at exactly 5 kg; a mutation that ignored the flag changed nothing, because at 5 kg the per-kilogram charge is zero. The flag was removed and one `>=` rule now covers every zone.

The approved behaviour change, case-insensitive country codes, lives in a separate function, and its test states exactly what changes:

```python
def test_approved_change_alters_exactly_the_expected_inputs() -> None:
    changed = {
        (c["weight_kg"], c["country"], c["express"])
        for c in load_golden()
        if shipping_cost_v2(c["weight_kg"], c["country"], c["express"]) != c["cost"]
    }
    assert changed == {(w, "us", e) for w in WEIGHTS for e in (False, True)}
```

Before switching callers, `Shadow(shipping_cost, shipping_cost_v2)` can run in production: callers still get the current price, mismatches are counted and the first 100 recorded, and a candidate exception is recorded instead of reaching the caller.

## Anti-patterns

- Refactoring without tests, or with tests that were changed in the same commit to match the new output.
- Mixing a refactor with a behaviour change, a dependency upgrade, or reformatting of unrelated files.
- "Fixing" a quirk during a refactor without approval or a test that lists what changed.
- Regenerating golden files to make tests pass without reviewing the diff.
- Shadow-comparing code that writes data, sends messages, or charges money.
- Temporary flags and shims with no owner or removal date.
- Large rewrites that switch all traffic at once, with no comparison and no rollback.

## Security considerations

Security checks are behaviour: a refactor must keep every authorization check, validation, encoding, and audit log on every path, and characterization tests should include denied requests and hostile input, not only the happy path. Shadow comparison records real arguments; treat the records as production data, minimize them, and restrict access. A new implementation receiving production input in shadow mode must not have broader permissions than the one it replaces.

## Performance considerations

A refactor can change performance without changing results: extra allocations, lost caching, or changed query patterns. Benchmark hot paths before and after. Shadow comparison doubles the work for sampled calls and, if run in the caller's thread, adds the candidate's latency; sample, time out, or compare asynchronously.

## Testing requirements

- Characterization tests or existing tests covering the touched behaviour before the structural change, including edge and hostile inputs.
- Golden files reviewed in the same way as code, with a documented regeneration command.
- Equivalence tests between old and new implementations for pure logic.
- A behaviour-change test that asserts the exact set of changed inputs.
- Mutation testing for critical logic after the refactor, with surviving mutations investigated.

## AI agent instructions

Do not refactor unrelated code while fixing a narrow defect. Before restructuring, state which tests cover the behaviour; if coverage is missing, add characterization tests first and commit them separately. Keep structural and behavioural changes in separate commits, and list every quirk you preserved or changed. Never update golden files or expected values to make a refactor pass without explaining each changed value. Report what evidence you produced and what remains unverified.

## Verification checklist

- [ ] Existing behaviour has an observable baseline (tests, golden files, or recorded comparisons).
- [ ] Structural and behavioural changes are in separate, reviewable commits.
- [ ] Each behaviour change has approval and a test listing the exact inputs that change.
- [ ] Public APIs, formats, errors, side effects, and security checks are preserved or their change is approved.
- [ ] Equivalence was checked for pure logic; mutation testing was run on critical logic.
- [ ] Shadow comparison, if used, is read-only, sampled, bounded, and time-limited.
- [ ] Temporary mechanisms have owners and removal criteria; rollback was tested.

## References

- [Development examples](../examples/development/README.md): golden file, equivalence tests, approved change, and shadow comparison.
- [Refactoring.com](https://refactoring.com/) (definition; checked 2026-12-07)
- [GitHub Scientist](https://github.com/github/scientist) (control and candidate comparison, side-effect warning; checked 2026-12-07)
- [Testing strategy](../10-testing-and-quality/testing-strategy.md), [git and change management](../13-git-and-workflows/git-and-change-management.md), and [release and rollback](../07-devops/release-and-rollback.md)

## Last reviewed

2026-12-07. Sources checked on that date; the example was run on Python 3.14.6 and 3.12.3. Review again when the testing strategy or release process changes.
