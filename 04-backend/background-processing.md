---
id: backend.background-processing
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Background processing

## Objective

Make queued and scheduled work durable, bounded, observable, and safe to repeat.

## Scope

Applies to message consumers, task queues, worker pools, scheduled jobs, and asynchronous workflows. Use [data integration](data-integration.md) for transaction and outbox boundaries, [distributed systems](../01-architecture/distributed-systems.md) for delivery and consistency trade-offs, and [timeouts, retries, and load balancing](../09-networking/timeouts-retries-and-load-balancing.md) for retries of synchronous calls.

## Current context (checked 2026-12-07)

- **Managed queues deliver at least once.** In Amazon SQS a received message is hidden for a visibility timeout (default 30 seconds, configurable from 0 seconds to 12 hours) and becomes visible to other consumers if it is not deleted in time. AWS states that the timeout does not guarantee a message is not delivered twice, and recommends a heartbeat that extends the timeout while work continues. The 12-hour limit counts from the first receive and extending does not reset it; AWS suggests Step Functions or smaller steps for longer work.
- **Broker deduplication is narrow.** SQS FIFO queues drop a resent message with the same deduplication ID within a 5-minute interval. That prevents duplicate sends, not duplicate processing: a consumer that crashes after its side effect still sees the message again.
- **Dead letters are a policy, not a default.** An SQS redrive policy moves a message to a dead-letter queue after `maxReceiveCount` receives; AWS warns that a value as low as 1 sends a message to dead letters after a single failed receive. A standard queue keeps a message's original enqueue time when it moves, so its dead-letter queue needs a longer retention period than the source (retention is 1 minute to 14 days, default 4 days).
- **Database queues use `SKIP LOCKED`.** PostgreSQL's documentation (version 19 has been current since 19 November 2026) says skipping locked rows gives "an inconsistent view of the data", unsuitable for general work but usable "to avoid lock contention with multiple consumers accessing a queue-like table". SQLite allows one writer; `BEGIN IMMEDIATE` takes the write lock at the start of the transaction instead of failing when a read later upgrades to a write.
- **Schedulers can miss or repeat runs.** Kubernetes and GKE CronJobs expose `concurrencyPolicy` (`Allow`, the default; `Forbid`; `Replace`) and `startingDeadlineSeconds`, after which a missed run counts as failed; GKE warns that leaving the deadline unset can lead to the same CronJob running several times at once.
- **Retries multiply.** The Amazon Builders' Library recommends retrying at a single layer (three retries at each of five layers can multiply the load on the bottom layer 243 times), capped exponential backoff with jitter, a local retry budget, and retries only for idempotent operations.

## Engineering principles

- **Accepted means durable.** Report success only after the work is persisted; a job that exists only in memory is a promise you cannot keep.
- **Duplicates are normal.** Design every job and consumer for at-least-once delivery; make the second run a no-op instead of hoping it never happens.
- **One owner at a time, provably.** A lease gives a worker time; a fencing token proves it still owns the job when it writes.
- **Every failure ends somewhere.** A job is done, waiting to retry, or dead with a reason; nothing loops forever or disappears.
- **Wall-clock schedules live in a time zone.** Compute each run from the local calendar, not by adding hours to the last run.

## Requirements

### Job contract and ownership

- Every job type MUST define an owner, payload schema and version, tenant and security scope, expected duration, resource cost, deduplication key, side effects, retryable failures, maximum attempts and age, cancellation behavior, and terminal outcomes.
- Persist or durably enqueue accepted work before the API reports acceptance, in the same transaction as the business change when one exists. A successful response MUST mean durable acceptance, not completion. Return an operation or job identifier and a status lookup path when callers need progress.
- Keep the message payload to identifiers and necessary immutable facts; fetch current sensitive data through an authorized data path. Do not trust a serialized role or tenant claim as current authorization. Recheck access or capture a reviewed authorization decision appropriate for the workflow.
- Workers MUST use least-privilege identities and enforce tenant and resource authorization for every read, write, export, notification, or callback.

### Delivery, duplicates, and ordering

- State whether the broker or worker offers at-most-once, at-least-once, or another delivery model, and its documented scope. Assume duplicate delivery unless the end-to-end side effect is protected by an atomic mechanism.
- Make a consumer idempotent using a durable message or job identity and an atomic state transition with its business effect, or an equivalent provider-supported deduplication contract. Keep deduplication state at least as long as redelivery or replay is possible; a broker's deduplication window (5 minutes for SQS FIFO) is usually shorter than a replay.
- Pass the job or event identity as an idempotency key to every external side effect (e-mail, payment, another service), because a retry after a crash repeats the call.
- Require ordering only where the business invariant needs it. Define the ordering key or partition and what happens when one message fails; ordering can reduce throughput and a poison item can block a partition.
- Exactly-once delivery claims MUST specify the participating boundaries and failure cases. Broker-level deduplication does not prove an external e-mail, payment, or database side effect occurred exactly once.

### Leases, retries, and dead letters

- Classify errors into retryable, terminal, and operator-action outcomes. Retry only transient failures, with capped exponential backoff and full jitter, a maximum attempt count, and an overall age or deadline. Do not retry cancellation, malformed payloads, failed authorization, permanent constraint violations, or overload indefinitely, and retry at one layer only.
- Set the lease or visibility timeout longer than normal processing, and extend it with a heartbeat for long tasks. Protect completion and failure updates with a fencing token or version that changes on every lease, so a worker whose lease expired cannot overwrite the new owner's result.
- A job whose worker dies on its final attempt MUST still reach a terminal state; count receives or leases, not only reported failures.
- Send exhausted and poison messages to a dead-letter path with original identity, reason category, attempt count, safe diagnostic context, and trace context. Restrict access and retention because payloads may contain sensitive data, and keep dead letters longer than the source queue.
- Define who triages, repairs, redrives, or discards dead-letter messages. Replay MUST be authorized, audited (who, when, why), bounded, and safe against duplicate effects.

### Backpressure, schedules, and shutdown

- Bound queue length, per-tenant admission, worker concurrency, prefetch, payload size, and downstream fan-out. When capacity is reached, apply a documented backpressure policy: reject new work, defer it, or shed lower-priority work.
- Monitor the age of the oldest due job, queue depth, active, failed, and retried jobs, worker saturation, dead-letter growth, and schedule lag. Alert on user-impacting age thresholds rather than a universal queue size.
- Scheduled tasks MUST define a named time zone, the behavior for nonexistent and repeated local times at daylight-saving changes, missed-run behavior (deadline and catch-up limit), overlap policy, leader or partitioning strategy, and idempotency. A cron schedule alone does not prevent duplicate runs across replicas: give each slot a durable key.
- On graceful shutdown, stop accepting new work, finish or safely release in-flight leases within a deadline, flush durable telemetry, and exit. Forced termination MUST leave work recoverable by lease expiry.

### Transactional publication

When a database commit must publish a message, use a transactional outbox or a platform-supported atomic integration. The publisher and consumer must tolerate duplicate delivery. See [data integration](data-integration.md).

## Recommended practices

- Prefer a managed durable queue when it meets workload, data location, operational, and security requirements. A local in-memory queue is suitable only for ephemeral work whose loss on restart is acceptable.
- Keep handlers small: validate and version the envelope, establish trace and security context, invoke one use case, record an outcome, and acknowledge only after the defined durable transition.
- Use separate queues or concurrency budgets for jobs with different latency, resource, or failure characteristics so one workload cannot starve another.
- When the queue lives in the application database, commit the handler's database writes in the same transaction as the job's completion, guarded by the fencing token.
- Let the scheduler enqueue jobs rather than run them, so scheduled work gets the queue's retries, dead letters, and telemetry.

## Implementation examples

The tested [background-job examples](../examples/background-jobs/README.md) implement a SQLite job queue with leases, fencing tokens, backoff, dead letters, and redrive; a worker; an outbox; and a scheduler. The fencing check is part of every update after the lease:

```python
def _fenced(db, sql, params, held):
    cursor = db.execute(
        sql + " WHERE id = ? AND state = 'leased' AND lease_token = ?",
        (*params, held.job_id, held.token),
    )
    if cursor.rowcount != 1:
        raise StaleLease(f"job {held.job_id}: token {held.token} is no longer current")
```

The worker runs the handler and the completion in one transaction, so a worker whose lease was taken over gets `StaleLease` and its writes roll back:

```python
with transaction(db):          # BEGIN IMMEDIATE ... COMMIT, or ROLLBACK on any exception
    handler(db, held.payload)
    queue.complete(db, held)   # fenced by lease_token
```

Backoff uses full jitter, `delay = random() * min(cap, base * 2 ** (attempt - 1))`, with the exponent bounded so a large attempt count cannot overflow. A daily 02:30 job in `America/New_York` runs at 03:30 on the spring-forward day and once, at the first 01:30, on the fall-back day, because each slot is computed from the local calendar with `zoneinfo`:

```python
datetime.combine(day, schedule.at, tzinfo=schedule.tz).astimezone(UTC)   # fold=0
```

On PostgreSQL the claim step is a short transaction that skips rows other workers hold (this query is not executed by the example):

```sql
UPDATE jobs SET state = 'leased', lease_owner = $1, lease_until = now() + $2,
       lease_token = lease_token + 1, attempts = attempts + 1
WHERE id = (
  SELECT id FROM jobs
  WHERE (state = 'ready' AND available_at <= now())
     OR (state = 'leased' AND lease_until <= now())
  ORDER BY available_at, id
  FOR UPDATE SKIP LOCKED
  LIMIT 1)
RETURNING id, kind, payload, attempts, lease_token;
```

The example runs on Python 3.12 and 3.14 in CI, with 75 tests and 53 mutations that each fail at least one test.

## Anti-patterns

- Returning "accepted" before the job is persisted, or keeping accepted work only in memory.
- Acknowledging or deleting a message before its side effect is durable, or after a side effect that is not idempotent.
- Completing a job without checking that the lease is still yours; a lease without a fencing token.
- Retrying every exception, retrying forever, retrying without jitter, or retrying at several layers.
- A dead-letter queue nobody watches, with shorter retention than its source, or redriven without an audit trail.
- Scheduling in UTC offsets or adding 24 hours to the last run for a wall-clock job; running a cron job on every replica.
- Backfilling every missed run after an outage, or silently dropping them without a record.
- Holding a database lock or transaction open while calling a slow external service.

## Security considerations

Jobs run later and with a service identity, so they bypass the request's authentication. Authorize each job against current permissions and the tenant it belongs to, and do not trust roles serialized into the payload. Payloads and dead letters often hold personal data; restrict who can read and redrive them, set retention, and keep error summaries short and free of payloads and secrets. A redrive endpoint is a privileged operation: authenticate it, record the actor and reason, and rate-limit it. Validate payload size and schema before work starts, because a queue is an input like any other.

## Performance considerations

Size the lease from the measured p99 processing time plus a margin, and use heartbeats instead of very long leases, which delay recovery after a crash. Tune concurrency and prefetch to the downstream system's capacity rather than the worker's CPU. Batch receives and acknowledgements where the broker supports them, and use long polling instead of tight polling loops. Alert on the age of the oldest due job, which reflects user impact, rather than queue depth alone. In a database queue, index the claim predicate (`state`, `available_at`) and archive finished jobs so the table stays small.

## Testing requirements

- Duplicate and out-of-order delivery; a crash before and after the side effect and before and after acknowledgement.
- Lease expiry with two workers: the stale worker's completion, heartbeat, and failure are rejected and its writes roll back.
- Retry exhaustion, permanent errors, a worker that dies on every attempt, dead-letter contents, and an audited redrive.
- Backoff bounds with an injected random source; no real sleeps in unit tests.
- Schedules across daylight-saving changes in at least one zone, missed runs after downtime, and two replicas ticking at once.
- Overload with realistic message sizes and downstream latency; graceful shutdown with in-flight jobs.

## AI agent instructions

Do not launch background tasks without durable ownership and shutdown behavior. Trace each job to its data and authorization boundaries. State delivery semantics and retryable errors, then test duplicates, lease expiry, and partial failure. Inject the clock and random source so tests are deterministic. Do not claim "exactly once" from a broker feature alone.

## Verification checklist

- [ ] Each job type has an owner, schema version, deduplication key, retry classification, attempt and age limits, and terminal outcomes.
- [ ] Acceptance is durable and, where there is a business change, in the same transaction.
- [ ] Consumers are idempotent; external calls carry an idempotency key.
- [ ] Leases have heartbeats and fencing tokens; stale workers cannot write.
- [ ] Backoff is capped, jittered, and bounded by attempts and age; retries happen at one layer.
- [ ] A worker that dies on its final attempt still ends in dead letters.
- [ ] Dead letters have an owner, longer retention than the source, restricted access, and audited redrive.
- [ ] Schedules name a time zone and define gap, fold, missed-run, overlap, and replica behavior.
- [ ] Oldest-job age, depth, failures, dead letters, and schedule lag are monitored.
- [ ] Shutdown releases or finishes in-flight work within a deadline.

## References

- [Amazon SQS visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html), [queue parameters](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-configure-queue-parameters.html), [dead-letter queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html), and [exactly-once processing in FIFO queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues-exactly-once-processing.html) (checked 2026-12-07)
- [PostgreSQL: SELECT, the locking clause](https://www.postgresql.org/docs/current/sql-select.html) (version 19; checked 2026-12-07)
- [SQLite: transactions](https://www.sqlite.org/lang_transaction.html) (checked 2026-12-07)
- [Google Kubernetes Engine: CronJobs](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/cronjobs) (checked 2026-12-07)
- [Amazon Builders' Library: Timeouts, retries, and backoff with jitter](https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter) (checked 2026-12-07)
- [PEP 495: Local time disambiguation](https://peps.python.org/pep-0495/) and [Python `zoneinfo`](https://docs.python.org/3/library/zoneinfo.html), behavior verified by the example's tests on Python 3.12 and 3.14
- [OpenTelemetry specifications](https://opentelemetry.io/docs/specs/) for propagating trace context from the request to the job
- [Distributed systems](../01-architecture/distributed-systems.md) and [data integration](data-integration.md), repository guidance

## Last reviewed

2026-12-07. Sources checked on that date. The Kubernetes CronJob page did not render its article text for this review, so CronJob behavior is cited from the GKE documentation. Review again when the selected queue or scheduler changes its delivery, visibility, or retention limits.
