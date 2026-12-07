# Background-job examples

Executable evidence for the [background processing](../../04-backend/background-processing.md) and [data integration](../../04-backend/data-integration.md) standards. The code uses only the Python standard library: SQLite in write-ahead-log (WAL) mode stands in for the database, and a fake broker stands in for the message system. Time is passed in as a value, so the tests control the clock and never sleep.

## What it contains

| File | What it does |
| --- | --- |
| `jobs/db.py` | Opens connections in WAL mode and runs every multi-statement change in a `BEGIN IMMEDIATE` transaction, which takes the write lock at the start and rolls back on any exception, including an interrupt. |
| `jobs/queue.py` | A durable job queue: enqueue with a deduplication key, inside the caller's transaction if there is one; leases with a deadline and a fencing token that increases on every lease; heartbeats that extend the lease; capped exponential backoff with full jitter; dead letters after the last attempt, after a permanent error, or when a worker dies during the final attempt; an audited redrive; and depth and age statistics. |
| `jobs/worker.py` | Runs one job. The handler's database writes and the completion commit in one transaction, so a worker whose lease was taken over has its writes rolled back. A `TransientError` is retried; any other exception goes straight to dead letters with a bounded error summary; an interrupt propagates and the job is recovered after its lease expires. |
| `jobs/outbox.py` | A transactional outbox: the order and its event commit together. The relay publishes in order, stops at the first failure, and marks an event only after the broker accepted it, so delivery is at least once. The consumer records each event id in an inbox in the same transaction as its effect, so duplicates change nothing. Also the dual-write anti-pattern, and pruning that never deletes unpublished events. |
| `jobs/schedule.py` | Daily schedules at a wall-clock time in a named IANA time zone: one slot per day across daylight-saving changes, a deadline after which a missed slot is skipped, a bounded catch-up after downtime, and a cursor. Each due slot is enqueued as a job with the key `schedule:<name>:<local date>`, so two replicas, or a cursor restored from an old backup, still produce one job per slot. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_db.py` (6) | WAL mode and foreign keys are on; reconnecting keeps data; a transaction commits on success and rolls back on an error or an interrupt; `BEGIN IMMEDIATE` blocks a second writer at once while readers still see the last committed state. |
| `test_queue.py` (29) | Deduplication returns the existing job; enqueue rolls back with the caller's transaction; delayed jobs wait until their time; the oldest due job is leased first; two workers never hold the same job; an expired lease moves to a new worker and the old worker's completion, heartbeat, and failure are rejected; the token, not the clock, decides ownership; the backoff ceiling doubles to the cap and jitter spreads it from zero to the ceiling, even for 10,000 attempts; retryable failures wait for the backoff; the last attempt and permanent errors go to dead letters; a job whose worker crashes on every attempt ends dead instead of looping; redrive resets the attempts, records who and why, and refuses live jobs; the statistics separate due, delayed, leased, and dead jobs and report the oldest due job's age; four threads with their own connections lease 40 jobs, each exactly once. |
| `test_worker.py` (10) | Success commits the handler's writes and the completion together; a transient error rolls back the attempt and succeeds after the backoff; repeated transient errors end in dead letters; a bug and an unknown job kind go to dead letters without retrying; a zombie worker's writes are rolled back and it cannot reschedule a job it lost; an interrupt propagates and the job runs again after its lease; error summaries are bounded. |
| `test_outbox.py` (14) | The order and event commit together or not at all; dual writes lose the event when the publish fails; the relay publishes in order, honours the batch size, stops at a failure, and resumes; a lost acknowledgement publishes the event twice and the consumer applies it once; unknown topics are rejected; pruning keeps unpublished and recent events; with five random seeds, a broker that rejects or loses acknowledgements for about 30 % of events still yields every event and the correct revenue totals. |
| `test_schedule.py` (16) | In New York, 02:30 on the spring-forward day runs at 03:30 and 01:30 on the fall-back day runs once, at the first occurrence; Madrid's transitions; adding 24 hours drifts off the wall-clock time; slot windows are half-open; an evening slot is found when the UTC date is already the next day; naive datetimes and invalid schedules are rejected; after downtime the default runs only the newest slot and reports the skipped ones; a deadline and a catch-up limit combine; the first tick does not backfill; two replicas create one job; a restored cursor plans a slot again but the deduplication key holds; a clock that moves backwards enqueues nothing; a scheduled slot runs through the queue and worker. |

## Run it

Python 3.12 or newer. The package itself has no dependencies; the lock file pins the test tools.

```bash
cd examples/background-jobs
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

## Recorded result

On 2026-12-07 in a Linux container: 75 passed on Python 3.14.6 and on Python 3.12.3. Tools: pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict). The four-thread leasing test passed 25 times in a row across both versions.

Fifty-three mutations each failed at least one test. They covered the transaction (a deferred `BEGIN`, no rollback on an interrupt, no WAL), the queue (deduplication replacing the job, zero attempts allowed, a poison job looping, off-by-one due and expiry boundaries, live leases stolen, the wrong order, the token not incremented or not returned, the fence weakened or removed, stale results ignored, retries past the limit, permanent errors retried, no backoff, no cap, the wrong exponent, no jitter, heartbeats from the old deadline, redrive without resetting attempts, of a live job, or without a reason, and wrong statistics), the worker (transient errors not retried, bugs retried, completion outside the handler's transaction, stale reported as done, unbounded error text), the outbox (the event written outside the order's transaction, marking before publishing, publishing out of order, pruning unpublished events, a consumer without deduplication, any topic accepted, revenue overwritten), and the scheduler (the second occurrence of an ambiguous time, the time zone ignored, wrong interval ends, a window that starts in UTC, the deadline ignored, skipped slots not reported, the oldest slots kept instead of the newest, invalid schedules allowed, backfilling on the first tick, a backwards clock moving the cursor, and an unstable deduplication key). One mutation survived the first version of the tests (the window starting on the UTC date); the evening-slot test was added and now catches it.

## Limits

- SQLite has one writer at a time, and the worker holds the write lock while the handler runs. That keeps the example small and makes the handler's writes atomic with the completion, but it serializes workers. On PostgreSQL, claim jobs with `SELECT ... FOR UPDATE SKIP LOCKED` in a short transaction, keep the lease and fencing token, and do not hold row locks during slow work.
- Only the database part is atomic. A handler that calls another system (e-mail, payments, another service) must pass an idempotency key such as the job id, because a retry after a crash calls that system again.
- The relay is a single process. Running several relays needs a lease on outbox rows, or a change-data-capture tool that reads the database log instead of polling.
- The scheduler supports a daily wall-clock time, not full cron expressions, and does not prevent one slot's run from overlapping the next; long jobs need an overlap policy (skip, queue, or replace) on top.
- Backpressure, per-tenant fairness, cancellation, and graceful shutdown are requirements in the standard but are not exercised here.
