---
id: technology.language.rust
status: draft
owner: Rust Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Rust

## Version context

Declare the minimum supported Rust version and toolchain in project configuration; verify crate compatibility before changing either.

## Recommended architecture and structure

Use Cargo packages/workspaces to reflect deployable units and ownership. Keep modules cohesive and expose a deliberate public API. Use traits for genuine substitution or generic behavior, not to mirror every function.

## Conventions

Run rustfmt and clippy. Prefer ownership and borrowing that make lifetimes understandable. Model recoverable failures with Result and domain enums; reserve panic for violated programmer invariants that should terminate the operation.

## Implementation example

Return conversion failure to the caller instead of truncating an untrusted integer or panicking.

    fn parse_port(value: i64) -> Result<u16, std::num::TryFromIntError> {
        u16::try_from(value)
    }

## Dependencies and security

Pin and review crates; check maintenance, license, unsafe code, build scripts, and advisories. Isolate unsafe blocks and document invariants. Validate serialized input and use reviewed cryptographic crates rather than custom implementations.

## Testing and performance

Use unit and integration tests plus property/fuzz tests for parsers or critical invariants. Test feature combinations actually supported. Profile release builds; avoid clone removal that makes ownership logic harder without measured benefit.

## Deployment and anti-patterns

Build reproducibly for target triples, generate an SBOM where required, run with least privilege, and handle signals and graceful shutdown. Avoid excessive trait abstraction, panics on expected I/O errors, unreviewed unsafe, and unbounded task spawning.

## Production readiness

- [ ] Toolchain and minimum supported version are explicit
- [ ] Cargo.lock policy, crate review, fmt, clippy, and tests are enforced
- [ ] Unsafe blocks and concurrency/resource bounds are reviewed
- [ ] Target artifact, signal handling, and runtime identity are tested

## References

- Rust learning resources: https://www.rust-lang.org/learn
- The Rust Book: https://doc.rust-lang.org/book/
- Cargo documentation: https://doc.rust-lang.org/cargo/

## Last reviewed

2026-12-05
