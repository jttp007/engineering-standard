---
id: development.type-safety
status: draft
owner: Development Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Type safety

## Objective

Use the type system to make contracts, distinctions, and invalid states visible to developers and tools, and pair it with runtime validation wherever data comes from outside the program, because types describe what code expects and do not check what actually arrives.

## Scope

All languages with static types or optional type annotations. Covers domain modelling with types, runtime validation at boundaries, nullability, exhaustive handling, escape hatches, checker configuration, and serialization. Related pages: [coding standard](coding-standard.md) for untrusted input in general, [error handling](error-handling.md) for reporting validation failures, and the [language pages](../14-technology-standards/languages/typescript.md) for tool versions.

## Current context (checked 2026-12-07)

- **Python annotations are not enforced at runtime.** The `typing` documentation (now for Python 3.15.2) states: "The Python runtime does not enforce function and variable type annotations." `NewType` is "a callable that immediately returns whatever parameter you pass it", so it costs almost nothing and checks nothing. `TypeIs` (Python 3.13) narrows in both branches, while with `TypeGuard` (3.10) "type checkers cannot narrow the type of the variable at all" when it returns false; both are promises the checker trusts without verifying.
- **Python 3.15 was released on 9 October 2026.** Its typing additions include PEP 728 (`TypedDict` with typed extra items), PEP 747 (`TypeForm`), PEP 800 (disjoint bases), and PEP 661 (a built-in `sentinel` type).
- **mypy 2 changed defaults.** mypy 2.0 turned on `--local-partial-types` and `--strict-bytes` (so `bytearray` and `memoryview` are no longer accepted as `bytes`), dropped Python 3.9 as a target, and added experimental parallel checking (`--num-workers`); 2.4.1 is the current release.
- **TypeScript 7.0 is a native port with `strict` on by default.** Released on 8 July 2026, it reports full builds "typically" 8 to 12 times faster, makes `strict` `true` by default, and no longer supports `target: es5`, `baseUrl`, or `moduleResolution` `node10` and `classic`.

## Engineering principles

- **A type is a claim; a runtime check is evidence.** Inside the program the checker keeps claims consistent; at the boundary only runtime code can establish them.
- **Parse into types that carry the guarantee.** Convert raw input once into a value whose type means "already checked", so later code cannot receive the raw form by mistake.
- **Make distinctions the checker can see.** Two identifiers, two units, or a local date and an instant should not be interchangeable just because both are strings or numbers.
- **Every escape hatch is a place where bugs hide.** Each `cast`, `Any`, `as`, `!`, `unsafe`, or suppression needs a reason, a narrow scope, and a runtime check where the claim could be wrong.

## Requirements

### Modelling

- Give identifiers distinct types (`NewType`, branded types, value objects, or wrapper structs) when mixing them up would be a bug, such as a user id passed as an order id.
- Represent money in integer minor units or a decimal type with an explicit currency, never in binary floating point. Refuse arithmetic across currencies.
- Distinguish instants (with an offset, stored in UTC) from local dates and wall-clock times with a named time zone. Reject naive timestamps at boundaries.
- Model closed sets of values as enums or literal unions, and make illegal combinations unrepresentable with separate types or tagged unions instead of optional fields that must be "set together".
- Make nullability explicit. Distinguish "absent", "null", and "empty" only where the contract needs it, and document the rule.
- Prefer immutable value types for domain values, and check their invariants in the constructor so that a value smuggled past the checker still fails.

### Runtime validation at boundaries

- Validate at runtime everything that enters the program: HTTP bodies and headers, messages, files, environment variables, database rows from a schema you do not control, and responses from other services. Types do not validate JSON, rows, or environment strings.
- Use one parser per input type that rejects unknown fields, checks required fields and exact formats, rejects booleans where integers are expected, bounds sizes, and reports every problem with a location. The [coding standard](coding-standard.md) has the full input rules.
- Treat parsed-but-unvalidated data as an opaque type (`object` in Python, `unknown` in TypeScript), never as `Any` or `any`, so the checker forces narrowing before use.
- Plan for values from newer producers: decide whether an unknown enum value is rejected, mapped to an "unknown" case, or passed through, and test it.

### Exhaustiveness and narrowing

- Handle closed variants exhaustively and make a missing case a type error (`assert_never` in Python, a `never` check in TypeScript, sealed types with pattern-matching `switch` in Java and C#, `match` in Rust).
- Narrow optional values before use with an explicit check; do not use non-null assertions to silence the checker.
- Keep type guards (`TypeGuard`, `TypeIs`, TypeScript `is` predicates) small and unit-tested, because the checker trusts them blindly.

### Escape hatches

- Every `cast`, `Any`, `as`, non-null assertion, `unsafe` block, reflection call, or suppression must be local, carry a written reason, and name the specific error code it suppresses (`# type: ignore[arg-type]`, `// @ts-expect-error` with a comment).
- Do not weaken strictness globally to fix a local problem. Relax per module, with an owner and a plan to remove the exception.
- Contain foreign-function, reflection, and dynamic-language boundaries behind typed wrappers that validate what crosses them.

### Checker configuration

- Run the type checker in CI in strict mode for new code (mypy or pyright `strict`, TypeScript `strict`, C# nullable reference types, Kotlin or Java nullability annotations checked by a tool). Treat checker errors as build failures.
- Bring legacy code under strict checking module by module with a recorded list that only shrinks, rather than excluding it forever.
- Pin the checker version in the lock file, because new versions add checks and change messages; upgrade deliberately and fix or record the new findings.

### Serialization

- Define each wire format explicitly: field names, timestamps as ISO 8601 with an offset, money as integer minor units or decimal strings, enums as strings, and whether unknown fields are an error.
- Keep the wire type and the domain type separate when they evolve at different speeds, and convert in one tested place.
- Treat public types (API schemas, library interfaces, persisted formats) as contracts covered by [API compatibility](../04-backend/api-design.md) rules.

## Language-aware guidance

| Language | Strict checking | Runtime validation at boundaries | Watch for |
| --- | --- | --- | --- |
| Python | mypy or pyright in strict mode; `NewType`, `Literal`, `Enum`, frozen dataclasses | A hand-written parser or a schema library such as Pydantic; `__post_init__` checks for invariants | `Any` from untyped libraries, `cast`, `TypeGuard` mistakes, `bool` being an `int` |
| TypeScript | `strict` (default in 7.0), plus `noUncheckedIndexedAccess` and `exactOptionalPropertyTypes` where practical | A schema library or hand-written parser on `unknown`; `JSON.parse` returns `any` | `as`, `!`, `any`, and declaration files that do not match the runtime |
| Go | Distinct named types for identifiers and units; `go vet` and staticcheck | `encoding/json` with `Decoder.DisallowUnknownFields`, followed by explicit checks | Zero values that look valid, nil pointers and interfaces, `interface{}` maps |
| Java and Kotlin | Records, sealed interfaces with exhaustive `switch`, Kotlin null safety; nullability annotations checked by a tool in Java | Bean Validation or explicit constructors that check invariants | Platform types from Java in Kotlin, raw types, unchecked casts |
| C# | Nullable reference types enabled with warnings as errors; records | Explicit validation after deserialization; `System.Text.Json` options for unknown members | `!` (null-forgiving operator), `dynamic`, reflection |
| Rust | Newtypes, enums with exhaustive `match`, `#[non_exhaustive]` for public enums | `serde` with `deny_unknown_fields` and validated constructors | `unsafe`, `unwrap()` on input-derived values, `as` numeric casts that truncate |

## Recommended practices

- Choose types that make the common mistake impossible rather than documenting it.
- Keep generic types readable; if a signature needs a comment to be understood, introduce a named type.
- Use `ParamSpec` or equivalent when wrapping functions, so wrappers keep the wrapped signature.
- Prefer `TypeIs` over `TypeGuard` on Python 3.13 and newer, because it narrows in both branches.

## Implementation examples

The tested [development example](../examples/development/README.md) shows each claim. Distinct identifiers, a closed currency set, and money that re-checks its invariants:

```python
UserId = NewType("UserId", str)
OrderId = NewType("OrderId", str)
Currency = Literal["USD", "EUR", "PAB"]

@dataclass(frozen=True, slots=True)
class Money:
    cents: int
    currency: Currency

    def __post_init__(self) -> None:
        if type(self.cents) is not int:  # bool is a subclass of int
            raise TypeError("cents must be an int")
        if self.currency not in CURRENCIES:
            raise ValueError("unsupported currency")
```

Exhaustive handling, so a new status without a case is a type error:

```python
def next_action(status: Status) -> str:
    match status:
        case Status.PENDING:
            return "collect payment"
        case Status.PAID:
            return "ship"
        case Status.SHIPPED | Status.CANCELLED:
            return "none"
        case _:
            assert_never(status)
```

`parse_order(data: object) -> Order` is the only way from decoded JSON to an `Order`. For an input with four bad fields it raises one error listing all of them, each with a JSON Pointer and a fixed message such as `("/lines/0/quantity", "must be between 1 and 999")`, and never the submitted value. Timestamps without an offset are rejected; those with one are stored in UTC.

The example's tests run mypy 2.4.1 in strict mode over small snippets and record what it does and does not catch:

| Snippet | mypy result |
| --- | --- |
| `cancel(UserId("usr_abcd1234"))` where `cancel` takes an `OrderId` | Error `[arg-type]` |
| An enum gains `REFUNDED` and a `match` with `assert_never` is not updated | Error `[arg-type]` naming `Literal[Status.REFUNDED]` |
| `find(name).upper()` where `find` returns `str \| None` | Error `[union-attr]` |
| `Money(100, "GBP")` | Error `[arg-type]` |
| Assigning to a field of the frozen `Money` | Error `[misc]`, read-only |
| Calling a `Shadow` wrapper (typed with `ParamSpec`) with an argument missing | Error `[call-arg]` |
| A `TypeGuard[int]` that checks for `str`, a value typed `Any`, `cast(int, "100")`, and `# type: ignore[arg-type]` | No errors |

The last row is the reason for runtime checks: all four pass the checker, and `Money(cast(int, "100"), "USD")` is stopped only by `__post_init__`.

## Anti-patterns

- Assuming that a typed signature means the data was validated.
- `Any`, `any`, or `dict[str, Any]` flowing from a parser into domain code.
- Money as `float`; timestamps without offsets; identifiers as bare strings or integers that can be swapped.
- Optional fields that are only valid in certain combinations instead of separate types.
- `cast`, `as`, `!`, or `# type: ignore` without a reason or error code; global `strict = false` to silence one module.
- Default branches that silently handle unknown enum values where the set is meant to be closed.
- Type guards that are not tested.

## Security considerations

Type confusion at a boundary is a security bug: a boolean accepted as an integer, a string accepted where a number was checked, or an untyped field that reaches a query. Validate types at runtime before authorization and business checks run, and never let a type assertion substitute for an authorization check. Distinct identifier types reduce, but do not remove, the risk of using one tenant's identifier in another tenant's query; authorization still checks ownership.

## Performance considerations

Static types cost nothing at runtime in most languages, and `NewType` in Python costs one function call. Runtime validation costs grow with input size, so bound sizes before parsing. Large projects can speed up checking with incremental caches, mypy 2's experimental `--num-workers`, or TypeScript 7's native compiler.

## Testing requirements

- Tests for each boundary parser with malformed, absent, null, wrong-type, out-of-range, and unknown-field input, asserting the location and message of each problem.
- Tests that domain constructors reject invalid values even when the checker is bypassed (`cast`, `Any`).
- Unit tests for every type guard, including values it must reject.
- The type checker in strict mode in CI; for important guarantees, tests that run the checker on snippets that must fail, so a weakened type is caught.

## AI agent instructions

Trace data from deserialization to use and identify where each invariant is established. Do not fix a type error by adding `cast`, `Any`, `as`, `!`, or an ignore comment unless you can state why the claim is true; prefer narrowing or changing the type. Never weaken checker settings globally. When you add a type for a domain distinction, add the runtime check at the boundary that creates it and a test with malformed and absent values. Report remaining escape hatches you found in the code you touched.

## Verification checklist

- [ ] External input is runtime-validated by one parser per input type, with unknown fields rejected and bounds checked.
- [ ] Identifiers, units, money, and time semantics have distinct, explicit types.
- [ ] Nullability is explicit; optional values are narrowed before use.
- [ ] Closed variants are handled exhaustively and a missing case is a checker error.
- [ ] Escape hatches are local, explained, use specific error codes, and are backed by runtime checks.
- [ ] The checker runs in strict mode in CI with a pinned version; legacy exceptions are listed and shrinking.
- [ ] Wire formats are defined explicitly and converted in one tested place.

## References

- [Development examples](../examples/development/README.md): parsers, domain types, and the type-checker tests.
- [Python `typing` documentation](https://docs.python.org/3/library/typing.html) (for Python 3.15.2; checked 2026-12-07)
- [What's new in Python 3.15](https://docs.python.org/3/whatsnew/3.15.html) (released 9 October 2026; checked 2026-12-07)
- [mypy release notes](https://mypy.readthedocs.io/en/stable/changelog.html) (2.4.1 current; checked 2026-12-07)
- [Announcing TypeScript 7.0](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/) (8 July 2026; checked 2026-12-07)
- [TypeScript handbook](https://www.typescriptlang.org/docs/handbook/intro.html) and [the Rust book](https://doc.rust-lang.org/book/)
- [Coding standard](coding-standard.md) and [error handling](error-handling.md)

## Last reviewed

2026-12-07. Sources checked on that date; the Python examples and type-checker tests were run on Python 3.14.6 and 3.12.3 with mypy 2.4.1. The guidance for languages other than Python is drawn from their documentation and is not executed here. Review again when a supported language or checker changes its defaults.
