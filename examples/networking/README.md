# Networking examples

Executable evidence for the [network baseline](../../09-networking/network-baseline.md), [TLS and certificates](../../09-networking/tls-and-certificates.md), and [timeouts, retries, and load balancing](../../09-networking/timeouts-retries-and-load-balancing.md). Everything runs on `127.0.0.1` with the Python standard library plus `cryptography`, which generates a throwaway certificate authority for each test run. No external network is used.

## What it contains

| File | What it does |
| --- | --- |
| `netlab/certs.py` | A test CA (EC P-256, with the extensions strict verification expects) that issues server and client certificates with chosen names and validity dates. |
| `netlab/tls.py` | Client and server `SSLContext` factories with safe defaults (TLS 1.2 minimum, chain and host-name checks, SAN-only matching, optional mutual TLS), a small HTTPS server that closes gracefully after a failed handshake, and renewal timing. |
| `netlab/timeouts.py` | An HTTP request with a connect timeout, a per-read timeout, and an overall `Deadline` checked before every read. |
| `netlab/retry.py` | Retries limited to transient failures and safe requests, with exponential backoff, full jitter, `Retry-After`, an attempt limit, a deadline, and a shared retry budget. |
| `netlab/servers.py` | Misbehaving servers: one that accepts and never answers, one that drips a response a byte at a time, and one that returns scripted statuses and records what it received. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_tls.py` (17) | A valid certificate is accepted over TLS 1.3, and over TLS 1.2 when the client is capped; a TLS 1.1 client is refused by the server; a certificate for another name, an expired certificate, and one from an untrusted CA are rejected with the expected errors; a CN-only certificate is accepted by Python's default context but rejected by the hardened one; a client with verification disabled connects to an impostor without any error; mutual TLS admits a client with a certificate from the client CA and rejects one with none (`alert certificate required`) or from another CA (`alert unknown ca`); renewal is due after two thirds of any lifetime (398, 200, 100, 64, 47, and 6 days); monitoring reads the certificate that is actually served. |
| `test_timeouts.py` (5) | A socket without a timeout is still waiting after a second; a read timeout bounds a silent server; a 0.5-second per-read timeout lets a byte-by-byte response run for 2 seconds; an overall deadline stops it after 1 second; an expired deadline fails before connecting. |
| `test_retries.py` (17) | Transient 503s are retried with growing jittered waits; attempts are bounded; `Retry-After` is honoured, but not past the deadline; 400, 401, 404, 409, 422, and 500 are returned at once; a POST is not repeated without an idempotency key and is repeated with the same key when it has one; a refused connection is retried even for a POST; a timed-out POST is not repeated but a timed-out GET is; full jitter spreads 1,000 clients evenly; a 10% budget keeps 1,000 requests to a failing backend at 1,109 attempts instead of 3,000; retries at three layers send 27 requests to the backend, retries at one layer send 3. |

## Run it

Python 3.12 or newer.

```bash
cd examples/networking
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

## Recorded result

On 2026-12-07 in a Linux container: 39 passed on Python 3.14.6 with OpenSSL 3.5.7 (three consecutive runs), and 39 passed on Python 3.12.3 with OpenSSL 3.0.13. Tools: cryptography 51.0.1, pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict). The mutual TLS test was run 40 more times in a row without a failure after the graceful-close fix described below.

Mutations tried, each of which failed as intended:

- Turning the common-name fallback back on in the client context (the CN-only test failed).
- Lowering the server minimum to TLS 1.0 and the OpenSSL security level to 0 (the TLS 1.1 client was accepted).
- Treating POST as idempotent (two POST tests failed).
- Removing jitter (the spread test failed).
- Ignoring `Retry-After` (two tests failed).
- Using only the per-read timeout, without the deadline check between reads (the deadline test failed).
- Removing the retry budget (the outage test failed).

Two findings came from the tests rather than from documentation:

- Lowering only the server's minimum version to TLS 1.0 did not let the TLS 1.1 client in: OpenSSL 3's default security level rejects TLS 1.0 and 1.1 on its own. A server can therefore look correctly configured because of a library default. The example still sets the minimum explicitly so the intent survives a library change.
- The first version of the test server closed the socket immediately after a failed mutual-TLS handshake. About one run in 25, the client received "connection reset by peer" instead of the `certificate required` alert, because the kernel resets a connection that is closed with unread data. Shutting down the write side and draining briefly (a lingering close) fixed it.

## Limits

- Python's `ssl` module and OpenSSL only. Other TLS stacks (Go, Java, .NET, rustls, browsers) have different defaults; the CN fallback in particular is specific to Python.
- The negotiated key-exchange group (for example the hybrid post-quantum `X25519MLKEM768`) is not checked, because Python 3.14 does not expose it.
- Loopback only: no packet loss, latency, DNS, middleboxes, or load balancers. Connect timeouts to unreachable hosts are not exercised, because the result depends on the host's network.
- The retry budget and backoff are a teaching implementation. Production code should use the retry support of its HTTP client, SDK, or service mesh and configure it to the same rules.
