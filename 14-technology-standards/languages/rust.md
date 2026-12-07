---
id: technology.language.rust
status: draft
owner: Rust Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Rust

## Version context

- Status on 2026-12-07: the latest stable release is **Rust 1.100.1** (2026-11-27). Rust ships a new stable every six weeks and the project supports only the latest stable; there are no long-term-support lines. New code uses **edition 2024** (stable since 1.85).
- Declare the minimum supported Rust version (`rust-version` in `Cargo.toml`) and test it in CI: Cargo refuses to build on an older compiler, but nothing checks that the code really compiles on the version you declare. Pin the toolchain used for builds in `rust-toolchain.toml` or the CI step, and update it on a schedule rather than whenever a machine happens to update.
- Tested versions: Rust 1.100.1 and the declared minimum 1.90.0, with `cargo fmt --check`, `cargo clippy -D warnings`, and serde_json 1.0.157 (see [language examples](../../examples/languages/README.md)).

## Recommended architecture and structure

- A workspace of small crates when boundaries are real (domain, adapters, binaries); one crate is fine until then. Keep the library free of I/O decisions so it can be tested without a runtime, and put the binary's wiring in `main.rs`.
- Make invalid states unrepresentable: enums for closed sets (`Role::Member | Role::Viewer` instead of a `String`), newtypes for validated values, and constructors that return `Result`. Parse untrusted data into these types once, at the boundary.
- Choose ownership deliberately: borrow (`&str`, `&[T]`) in function parameters, own (`String`, `Vec<T>`) in stored data, and clone only where a profile shows it is cheap enough.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). In async code (usually Tokio), put a timeout on every network call (`tokio::time::timeout`), never block the executor (use `spawn_blocking` for CPU or blocking I/O), and make cancellation safe: a future can be dropped at any `.await`.

## Conventions

- Run `cargo fmt --check` and `cargo clippy --all-targets -- -D warnings` in CI. The example also denies `unwrap_used`, `expect_used`, `panic`, and `indexing_slicing` in `[lints.clippy]`, and sets `unsafe_code = "forbid"` in `[lints.rust]`; a test of the lint showed `slice[0]` rejected at build time.
- Return `Result` and propagate with `?`. Use a typed error enum (often with `thiserror`) in libraries and a context-carrying error (often `anyhow`) in binaries. Panics are for broken invariants, not for bad input.
- `str::len()` is a byte count. Use `chars().count()` for user-visible limits (Unicode scalar values) and `char::is_control` for control characters. Slicing a `&str` at a non-boundary byte panics; prefer `str::get(range)`, which returns `Option`.
- Integer overflow panics in debug builds and **wraps** in release builds unless `overflow-checks = true`. Use `checked_*`, `saturating_*`, or `try_from` where values come from input; the example's limit uses `max.saturating_add(1)`.
- `serde_json::Value` distinguishes a missing key (`None` from `get`) from `null` (`Some(Value::Null)`), which the shared vectors check. With `#[derive(Deserialize)]` and `Option<T>`, both become `None`; use `#[serde(deny_unknown_fields)]` when extra fields must be rejected.

## Dependencies and security

- Commit `Cargo.lock` (for libraries too, since 2023) and build with `--locked` in CI. Run `cargo audit` or `cargo deny check` for advisories, licenses, and duplicate versions. Enable only the crate features you use.
- Every `unsafe` block needs a `// SAFETY:` comment and a reviewer; forbid it in crates that do not need it. Run Miri on code that does.
- Bound reads from untrusted sources with `Read::take`, as `read_limited` does; `read_to_end` on a socket or upload otherwise grows memory without limit. Parameterize SQL (`sqlx` and `diesel` bind values); never `format!` user input into a query or a shell command (`Command::new(program).args(...)`, not `sh -c`).
- Use `rand::rngs::OsRng` or the `getrandom` crate for secrets and a constant-time comparison (`subtle`) for tokens.

## Testing and performance

- Unit tests live next to the code (`#[cfg(test)] mod tests`); integration tests in `tests/` use only the public API. The example's `tests/vectors.rs` runs the 26 shared vectors.
- Test the bound, not a proxy: `std::io::repeat(...)` looked like an endless reader, but its `read_to_end` special case hid the removal of `take()`. A custom reader that counts bytes served caught it (the mutation read 1 GiB before the test stopped it).
- Add property tests (`proptest`) and fuzzing (`cargo fuzz`) for parsers; `cargo mutants` automates the mutation checks used here.
- Profile release builds (`cargo build --release`, `perf` or `cargo flamegraph`), benchmark with Criterion, and avoid unneeded `clone`, `Box`, and `Arc<Mutex<_>>` on hot paths.

## Deployment and anti-patterns

- Ship release builds with `--locked`, strip symbols as needed, and run in a minimal non-root image (static `musl` builds or distroless). Decide `panic = "abort"` or `"unwind"` explicitly, handle `SIGTERM` for graceful shutdown, and keep debug symbols available for crash analysis.
- Anti-patterns: `unwrap()` on input-derived values; `as` casts that truncate silently (use `try_from`); unchecked arithmetic on sizes; `unsafe` without a safety argument; blocking calls in async tasks; unbounded `read_to_end`; `String` where an enum fits; ignoring `clippy` warnings.

## Production readiness

- [ ] Toolchain pinned; `rust-version` declared and tested; `Cargo.lock` committed and builds use `--locked`.
- [ ] `fmt`, `clippy -D warnings`, and tests pass in CI; `cargo audit` or `cargo deny` is clean.
- [ ] No `unsafe` without review and Miri; no `unwrap` or indexing on untrusted data.
- [ ] Reads, requests, and queues are bounded and have timeouts.
- [ ] Release build, non-root image, graceful shutdown, structured logs (`tracing`).

## Implementation example

```rust
/// Read at most `max` bytes. Fails instead of buffering an unbounded body.
pub fn read_limited(mut reader: impl std::io::Read, max: u64) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    let mut buf = Vec::new();
    // Take one byte more than the limit so "exactly max" and "too large" can be told apart.
    (&mut reader).take(max.saturating_add(1)).read_to_end(&mut buf)?;
    if u64::try_from(buf.len()).is_ok_and(|n| n > max) {
        return Err(std::io::Error::new(std::io::ErrorKind::InvalidData, "input too large"));
    }
    Ok(buf)
}
```

The shared-vector parser and `read_limited` are in [`examples/languages/rust`](../../examples/languages/README.md): 4 tests pass (one runs all 26 vectors) on Rust 1.100.1 and 1.90.0, with `fmt` and strict `clippy` clean. Counting bytes, removing `take()`, and indexing a slice each failed a test or the lint.

## References

- [Rust release notes](https://doc.rust-lang.org/stable/releases.html) and [Rust Forge: release channels](https://forge.rust-lang.org/); checked 2026-12-07.
- [The Rust Edition Guide: Rust 2024](https://doc.rust-lang.org/edition-guide/rust-2024/index.html).
- [The Cargo Book](https://doc.rust-lang.org/cargo/) (`rust-version`, lints table, `Cargo.lock`).
- [Clippy lints](https://rust-lang.github.io/rust-clippy/master/index.html) and [Rust API Guidelines](https://rust-lang.github.io/api-guidelines/).
- [std::io::Read::take](https://doc.rust-lang.org/std/io/trait.Read.html#method.take) and [the Rustonomicon](https://doc.rust-lang.org/nomicon/) for `unsafe`.
- [RustSec advisory database](https://rustsec.org/) and [cargo-deny](https://embarkstudios.github.io/cargo-deny/).
- crates.io data for `serde_json`, read 2026-12-07.
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
