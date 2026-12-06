---
id: technology.infrastructure.linux
status: draft
owner: Platform Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Linux servers

## Version context

Record distribution, release, kernel, init system, and support lifecycle. Use vendor security advisories and package sources for the chosen distribution.

## Architecture and structure

Separate application identity, data, logs, and configuration. Prefer immutable images or managed configuration over undocumented snowflake hosts. Document network, mount, process, and service dependencies.

## Conventions and dependencies

Use signed trusted package repositories and controlled updates. Manage services with systemd or the platform standard. Keep configuration under review and use explicit file ownership and modes.

## Security and testing

Apply timely security updates, minimal packages, SSH key/identity controls, host firewall, audit, time synchronization, and least privilege. Restrict sudo, protect logs and backups, and test patch/restore procedures in a representative environment.

## Performance and deployment

Monitor CPU, memory, disk, inode, file descriptors, I/O, network, and process limits. Use cgroups/system resource controls where applicable. Automate provisioning and health; deploy artifacts atomically and support rollback.

## Anti-patterns and production readiness

Avoid shared root accounts, manual untracked changes, exposed admin ports, unsupported distributions, and shell commands copied without path/impact review. Verify patching, access, monitoring, backup restore, capacity, and recovery.

## References

- Linux kernel documentation: https://docs.kernel.org/
- systemd documentation: https://www.freedesktop.org/software/systemd/man/
- CIS Benchmarks: https://www.cisecurity.org/cis-benchmarks

## Last reviewed

2026-12-05
