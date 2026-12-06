---
id: technology.infrastructure.nginx
status: draft
owner: Platform Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Nginx

## Version context

Record Nginx Open Source or Plus, version, modules, and package source. Use supported vendor packages and review security advisories.

## Architecture and structure

Use Nginx as reverse proxy, static server, or load balancer where those responsibilities fit. Keep upstream ownership and trust boundaries explicit. Store configuration in version control and separate site-level configuration from shared security defaults.

## Conventions and dependencies

Validate configuration with nginx -t before reload. Document included files, module dependencies, upstream health assumptions, and certificate paths. Keep container or OS package versions controlled.

## Security and testing

Set conservative request/header/body limits, safe TLS configuration per current guidance, and correct forwarded headers only from trusted proxies. Prevent open proxy behavior, restrict admin/status endpoints, protect private keys, and avoid leaking server version.

## Performance and deployment

Tune worker connections, buffering, keepalive, and cache based on workload and memory. Bound upload size and timeout. Reload gracefully and monitor upstream status, 4xx/5xx, latency, connection count, and certificate expiry.

## Anti-patterns and production readiness

Avoid broad proxy_pass exposure, blindly trusting X-Forwarded-For, public status endpoints, shared wildcard certificates without ownership, and unbounded buffers. Verify config, TLS, headers, upstream limits, logs, and reload recovery.

## References

- Nginx documentation: https://nginx.org/en/docs/
- Nginx security advisories: https://nginx.org/en/security_advisories.html
- IETF TLS recommendations: https://www.rfc-editor.org/rfc/rfc9325

## Last reviewed

2026-12-05
