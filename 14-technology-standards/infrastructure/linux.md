---
id: technology.infrastructure.linux
status: draft
owner: Platform Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Linux servers

## Version context

- Status on 2026-12-07:
  - **Ubuntu 26.04 LTS** (April 2026; 26.04.1 followed in August) has standard security maintenance to May 2031 and Expanded Security Maintenance (Ubuntu Pro) to May 2036. 24.04 LTS is maintained to May 2029 and 22.04 LTS to May 2027. Interim releases (26.10) get nine months.
  - **Debian 13 "trixie"** is the stable release (13.8, 2026-11-21) with regular security support to 2028-08-09 and LTS to 2030-06-30.
  - **RHEL 10** and its rebuilds (AlmaLinux, Rocky Linux) are the current enterprise line; RHEL 9 remains supported. Check Red Hat's life-cycle page for the minor release you run.
- Use an LTS or stable release with at least two years of security support remaining for new hosts, plan the next major upgrade before standard support ends, and track the exact release and kernel on every host. Container base images follow the same rule: their distribution must still be supported.
- Tested: systemd 255 (`systemd-analyze verify` and `security`) in a container, and the hardened unit running under systemd on the GitHub-hosted Ubuntu runner (see [infrastructure examples](../../examples/infrastructure/README.md)).

## Recommended architecture and structure

- Treat hosts as cattle: build them from code (cloud-init, Ansible, image pipelines such as Packer) and replace rather than repair. Manual changes on a host are drift; record them or rebuild.
- Each service runs under its own identity (a system user or systemd `DynamicUser=`), with configuration in `/etc`, state in `/var/lib/<service>`, logs to the journal, and code owned by root and not writable by the service.
- Separate roles across hosts or at least across systemd units with resource limits; keep administrative access paths (SSH, bastion, management agents) separate from service traffic.

## Conventions

- Run long-lived services as systemd units, not `nohup` or `screen`. Use `Type=exec` or `notify`, explicit `Restart=` and `TimeoutStopSec=`, and resource limits (`MemoryMax=`, `TasksMax=`, `LimitNOFILE=`).
- Apply the systemd sandboxing options by default, then relax only what the service needs: `DynamicUser=`, `ProtectSystem=strict`, `ProtectHome=`, `PrivateTmp=`, `PrivateDevices=`, `NoNewPrivileges=`, an empty `CapabilityBoundingSet=`, `RestrictAddressFamilies=`, `SystemCallFilter=@system-service`, `IPAddressDeny=`/`IPAddressAllow=`, and the `Protect*` kernel options. Grant writable paths with `StateDirectory=`, `CacheDirectory=`, or `ReadWritePaths=`.
- Score units with `systemd-analyze security <unit>` (and `--offline=true` for files in a repository). The example's hardened unit scores 0.9 (SAFE) against 9.4 (UNSAFE) for the same service without hardening; removing three of its settings raised the score to 4.3.
- Configuration files are owned by root with modes that deny world access when they contain anything sensitive; use drop-ins (`/etc/systemd/system/<unit>.d/*.conf`, `/etc/ssh/sshd_config.d/`) instead of editing vendor files.

## Dependencies and security

- Install packages only from the distribution's signed repositories or from vendor repositories with pinned signing keys (`signed-by=` in APT sources). Enable automatic security updates (`unattended-upgrades`, `dnf-automatic`) or a patch pipeline with a defined maximum delay per severity, and reboot or live-patch for kernel fixes ([vulnerability management](../../06-security/vulnerability-management.md)).
- SSH: keys or certificates only (`PasswordAuthentication no`, `KbdInteractiveAuthentication no`), `PermitRootLogin no`, named accounts with `sudo` for administration, and access through a bastion or a zero-trust proxy rather than SSH open to the internet. Prefer short-lived SSH certificates from an identity provider over long-lived authorized keys.
- Restrict `sudo` to named groups and specific commands where practical, and log it. Keep `root` without a usable password.
- Host firewall default-deny for inbound traffic (nftables, `ufw`, or `firewalld`), with only the service and management ports open. Keep SELinux (RHEL family) or AppArmor (Debian and Ubuntu) enforcing.
- Time synchronization (`chrony` or `systemd-timesyncd`), centralized logs shipped off the host, and audit rules for privileged actions (`auditd`) where compliance requires them. Use the CIS Benchmark for your distribution as a checklist, not as an unreviewed script.

## Testing and performance

- Test the hardening, not just its presence: the example verifies both units, asserts the exposure scores, and on a systemd host starts the hardened unit, checks it serves requests without root and with `NoNewPrivileges` set, and checks it stops with result `success`. A sandboxing option that breaks the service shows up there rather than in production.
- Test patching and reboots in a representative environment; test backup restores, not only backups ([backup and recovery](../../05-databases/backup-recovery-and-retention.md)).
- Monitor CPU, memory and pressure (PSI), disk space and inodes, I/O latency, file descriptors, network errors, and systemd unit failures. Tune with measurements (`perf`, `bpftrace`, `sar`), and size limits (`LimitNOFILE`, `net.core.somaxconn`) for the workload.

## Deployment and anti-patterns

- Deploy artifacts atomically (versioned directories with a symlink switch, packages, or images), restart with systemd, and keep the previous version for rollback. Prefer immutable images with configuration management only for what must differ per host.
- Anti-patterns: shared accounts or root logins; password SSH open to the internet; services running as root without need; units with no sandboxing; manual changes outside configuration management; disabled SELinux or AppArmor; unsupported releases; `curl | sudo bash` installers; logs only on the host; untested restores.

## Production readiness

- [ ] Supported distribution release with at least a year of security support left; kernel and packages patched within policy.
- [ ] Host built from code; drift detected and corrected.
- [ ] Services run as dedicated non-root identities with systemd sandboxing and resource limits; `systemd-analyze security` reviewed.
- [ ] SSH keys or certificates only, no root login, `sudo` logged; firewall default-deny; SELinux or AppArmor enforcing.
- [ ] Time synchronization, central logging, monitoring, and tested restore in place.

## Implementation example

```ini
[Service]
Type=exec
ExecStart=/usr/bin/python3 /usr/local/lib/es-demo/server.py
DynamicUser=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
SystemCallArchitectures=native
SystemCallFilter=@system-service
SystemCallFilter=~@privileged @resources
MemoryMax=128M
TasksMax=32
```

The full unit (about 40 settings), the unhardened baseline, and their tests are in [`examples/infrastructure/linux`](../../examples/infrastructure/README.md).

## References

- [Ubuntu release cycle](https://ubuntu.com/about/release-cycle) and [Debian trixie release information](https://www.debian.org/releases/trixie/); checked 2026-12-07.
- [Red Hat Enterprise Linux life cycle](https://access.redhat.com/support/policy/updates/errata).
- [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html), [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html), and [systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).
- [OpenSSH sshd_config](https://man.openbsd.org/sshd_config).
- [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) and [NIST SP 800-123, Guide to General Server Security](https://csrc.nist.gov/pubs/sp/800/123/final).
- Executable evidence: [infrastructure examples](../../examples/infrastructure/README.md).

## Last reviewed

2026-12-07
