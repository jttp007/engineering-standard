---
id: technology.infrastructure.nginx
status: draft
owner: Platform Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Nginx

## Version context

- Status on 2026-12-07 (nginx.org news): the **stable** branch is **1.30** (1.30.8, released 2026-11-23) and the **mainline** branch is **1.31** (1.31.10, same day). Stable receives only critical and security fixes; mainline gets new features and fixes too. 1.30.0 (April 2026) replaced 1.28 as stable, and earlier branches no longer receive fixes.
- Patch promptly: the last three releases fixed 16 CVEs between them, including use-after-free bugs in HTTP/2 and HTTP/3, a buffer overflow with `alias` and `try_files`, and an SNI bypass in stream client-certificate validation. Subscribe to nginx security advisories and to your distribution's or image's feed.
- **nginx 1.30 changed proxy defaults:** connections to upstream servers now use HTTP/1.1 with keepalive by default. Earlier releases used HTTP/1.0 and closed each upstream connection unless `proxy_http_version 1.1` and `proxy_set_header Connection ""` were set. The example confirmed the new default (removing both lines changed nothing on 1.30.8) and keeps them explicit for older builds.
- Record which product and build you run: nginx Open Source from nginx.org packages, a distribution package (often older, with backported fixes), an official container image, or the commercial NGINX Plus. Their versions and module sets differ.
- Tested version: nginx 1.30.8 (`nginx:1.30.8-alpine`, pinned by digest) in Docker (see [infrastructure examples](../../examples/infrastructure/README.md)).

## Recommended architecture and structure

- Use nginx for what it does well: TLS termination, reverse proxying and load balancing, static files, request limits, and caching. Keep application logic out of nginx configuration.
- Structure configuration as a small `nginx.conf` plus shared snippets (security headers, proxy settings, TLS) included where needed, and one file per site. Keep it in version control and deploy it the same way as code.
- Define a **default server** for every listening port that rejects unknown names: `return 444` for plain HTTP and `ssl_reject_handshake on` for TLS. Otherwise the first configured site answers for any `Host` header pointed at your addresses.
- Run nginx as a non-root user where the platform allows (ports above 1024, writable paths under a tmpfs), as the example does with a read-only root filesystem and no capabilities.

## Conventions

- Validate every change with `nginx -t` before `nginx -s reload`; reloads are graceful, restarts are not.
- `add_header` directives are **inherited only if the current level defines none**. A location that adds `Cache-Control` silently drops the security headers set at server level; include the security-header snippet again in that location. Add `always` so headers also appear on error responses; without it, the example's 404 and 413 responses lost every security header.
- Set request limits explicitly: `client_max_body_size`, `client_header_buffer_size`, `large_client_header_buffers`, and the client timeouts. The example rejects a 2 MiB body with 413 and a 9 KB header with 400.
- Rate-limit by client with `limit_req_zone` and `limit_req`, and return 429 (`limit_req_status 429`) rather than the default 503. Remember limits are per nginx instance.
- Use `proxy_pass` to named `upstream` blocks with `keepalive`, and set `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` deliberately.
- Log in a structured format (`log_format ... escape=json`) with request time and upstream time.

## Dependencies and security

- `server_tokens off` hides the version in the `Server` header and error pages; `proxy_hide_header X-Powered-By` strips framework banners from upstream responses.
- **Do not trust client-supplied forwarding headers.** Set `X-Forwarded-For` to `$remote_addr` at the edge (the example's test shows `$proxy_add_x_forwarded_for` passing a spoofed address straight to the application), and use `set_real_ip_from` only for the addresses of your own load balancers.
- TLS: `ssl_protocols TLSv1.2 TLSv1.3`, current certificates from an automated CA (ACME), `ssl_session_tickets off` unless keys are rotated, HSTS once HTTPS is reliable, and OCSP stapling where your CA supports it. Follow [RFC 9325](https://www.rfc-editor.org/rfc/rfc9325) and the Mozilla server-side TLS guidelines for cipher choices. Keep private keys readable only by the nginx user.
- Restrict status and admin endpoints (`stub_status`, NGINX Plus API) to internal addresses. Beware `alias` with a location that lacks a trailing slash (path traversal), and avoid `if` inside `location` except for `return` and `rewrite`.
- Third-party modules are code running in the nginx process: use only maintained modules, built for the exact nginx version.

## Testing and performance

- Test behavior against a running instance, as the example does: `nginx -t`, then requests that check status codes, headers, redirects, TLS versions, SNI handling, limits, and forwarded headers. Re-run the tests on every configuration change and every version upgrade.
- `worker_processes auto` and `worker_connections` sized to file-descriptor limits are the main capacity settings. Enable upstream `keepalive`, `sendfile` for static files, and gzip or Brotli only for compressible types. Use `proxy_cache` with explicit keys and lifetimes, and never cache responses that vary by user without `Vary` or cache bypass rules.
- Monitor request rate, status codes, latency including upstream time, active connections, and certificate expiry.

## Deployment and anti-patterns

- Ship configuration with the image or through configuration management, validate in CI, reload gracefully, and keep the previous configuration for rollback. In Kubernetes, note that the community **ingress-nginx** controller was retired in March 2026 and no longer receives fixes; migrate to a maintained controller (for example a Gateway API implementation). The F5 NGINX Ingress Controller is a separate, maintained product with different annotations.
- Anti-patterns: no default server, so unknown hosts reach an application; `add_header` in a location without re-adding security headers; trusting `X-Forwarded-For` from clients; public `stub_status`; unbounded body and header sizes; `server_tokens on`; TLS 1.0 or 1.1 enabled; editing live configuration without `nginx -t`; running an unsupported branch.

## Production readiness

- [ ] Supported branch at the latest patch; security advisories monitored.
- [ ] Default servers reject unknown hosts and SNI names; HTTP redirects to HTTPS; TLS 1.2+ only; certificates renewed automatically.
- [ ] Security headers on all responses, including errors and locations with their own headers.
- [ ] Body, header, timeout, and rate limits set; forwarded headers trusted only from known proxies.
- [ ] Configuration in version control, tested in CI against a running instance, reloaded gracefully; logs and metrics collected.

## Implementation example

```nginx
server {                       # unknown TLS names are refused before any certificate is shown
    listen 8443 ssl default_server;
    ssl_reject_handshake on;
}

server {
    listen 8443 ssl;
    server_name app.example.test;
    ssl_protocols TLSv1.2 TLSv1.3;
    include /etc/nginx/snippets/security-headers.conf;     # add_header ... always;

    location / {
        limit_req zone=per_ip burst=10 nodelay;
        include /etc/nginx/snippets/proxy.conf;            # X-Forwarded-For $remote_addr, timeouts
    }

    location /static/ {
        add_header Cache-Control "public, max-age=31536000, immutable" always;
        include /etc/nginx/snippets/security-headers.conf; # needed again: add_header here resets inheritance
        include /etc/nginx/snippets/proxy.conf;
    }
}
```

The full configuration, the compose stack, and 13 tests are in [`examples/infrastructure/nginx`](../../examples/infrastructure/README.md).

## References

- [nginx news](https://nginx.org/en/) and [security advisories](https://nginx.org/en/security_advisories.html); checked 2026-12-07.
- [ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html), [ngx_http_headers_module (`add_header`)](https://nginx.org/en/docs/http/ngx_http_headers_module.html), and [ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html).
- [How nginx processes a request (default servers)](https://nginx.org/en/docs/http/request_processing.html) and [ngx_http_ssl_module (`ssl_reject_handshake`)](https://nginx.org/en/docs/http/ngx_http_ssl_module.html).
- [RFC 9325: Recommendations for secure use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325) and [Mozilla server-side TLS](https://wiki.mozilla.org/Security/Server_Side_TLS).
- [Kubernetes blog: Ingress NGINX retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/).
- [OWASP HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html).
- Executable evidence: [infrastructure examples](../../examples/infrastructure/README.md).

## Last reviewed

2026-12-07
