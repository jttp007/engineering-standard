---
id: reliability.slos-and-alerting
status: draft
owner: Reliability Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# SLOs and alerting

## Objective

Measure reliability the way users experience it, agree how much unreliability is acceptable, and page a person only when that agreement is at risk: quickly for a serious outage, never for noise, and with an alert that stops soon after the problem does.

## Scope

Covers service level indicators (SLIs), service level objectives (SLOs), error budgets and the policy that spends them, latency SLIs from histograms, burn-rate alerting, low-traffic services, and how alert rules are defined, tested, and reviewed. Instrumentation (logs, traces, metric names) is in [observability](../04-backend/observability.md); what happens once a page fires is in [incident management](incident-management.md); the [reliability baseline](reliability-baseline.md) is the entry page for this section.

## Current context (checked 2026-12-07)

- **The SRE Workbook's multiwindow, multi-burn-rate method is the common default.** For a 99.9 % SLO over 30 days it recommends paging when the budget burns 14.4 times too fast over 1 hour (2 % of the budget spent) or 6 times over 6 hours (5 %), and opening a ticket at 1 times over 3 days (10 %), each confirmed by a short window of 1/12 of the long one (5 minutes, 30 minutes, 6 hours). It judges alerts by precision, recall, detection time, and reset time. Tools such as Sloth generate these rules from a short SLO definition (its own format, a Kubernetes resource, or OpenSLO).
- **HTTP latency has a standard metric.** In OpenTelemetry semantic conventions 1.45.0, `http.server.request.duration` is a stable histogram in seconds, with recommended bucket boundaries 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, and 10. It requires `http.request.method` (unknown methods become `_OTHER`) and `url.scheme`; `http.route` must be the low-cardinality route template, never the raw path.
- **Native histograms are stable in Prometheus.** Since Prometheus 3.8.0 (2 December 2025) they are a stable, opt-in feature enabled per scrape with `scrape_native_histograms`; the old feature flag becomes a no-op in 3.9. Kubernetes' own metrics gained native-histogram support as beta in v1.37 (September 2026). Native histograms need no bucket boundaries chosen in advance, which removes the "threshold is not a bucket boundary" problem below.

## Engineering principles

- **Measure the user's experience, not the server's.** A request that the load balancer dropped, or that succeeded after the client gave up, failed for the user.
- **An SLO is a decision tool.** It says when to spend effort on reliability instead of features, and it is only useful if the people who make that trade-off have agreed to it.
- **Alert on symptoms, investigate causes.** Page on budget burn, which users feel; use dashboards and tickets for CPU, memory, and other causes, which they may not.
- **Every page needs a person to act now.** If nobody needs to do anything within minutes, it is a ticket or a dashboard, not a page.

## Requirements

1. **SLI as a ratio of events.** Define each SLI as good events divided by valid events, and write down what makes an event valid (for example, excluding health checks and requests rejected as malformed by the client) and good (for example, a non-5xx answer within 300 ms). Measure as close to the user as practical: the load balancer or edge logs, or client telemetry, in addition to the service's own metrics.
2. **Few SLIs per user journey.** Typically availability and latency for request-driven services, freshness and completeness for pipelines, and durability for storage. Each has an owner and a dashboard showing the SLI, the target, and the remaining budget.
3. **Latency SLIs from histograms with a matching boundary.** Compute "fraction of requests faster than T" from histogram bucket counts with T equal to a bucket boundary (or from native histograms). Never average latencies, never average percentiles across instances or time ranges, and never interpolate an SLI between buckets.
4. **SLO with a window and a reason.** State the target and the window (a rolling 28- or 30-day window is typical) and why that target: user expectations, what the service achieved over the last months, and what its dependencies can deliver. Do not copy a target such as 99.9 % without that evidence; start at or slightly below what the service achieves today and tighten with data.
5. **SLO document.** Record each SLO with its owner, SLI specification and implementation, target, window, rationale, exclusions, and the error budget policy, and review it at least yearly or when the service changes significantly.
6. **Error budget policy agreed in advance.** Write down what happens when the budget is spent (for example, a release freeze except for urgent and security fixes until the service is back within its SLO), when a single incident spends a large share (for example, more than 20 % in four weeks requires a postmortem with a priority action item), how outages caused by other teams count, and who decides disputes. A policy that nobody with authority has signed is not a policy.
7. **Burn-rate alerts with two windows.** Page when the budget burns fast over both a long and a short window, and open a ticket for slow burns, using the Workbook values above for a 30-day window. For other windows or budgets, keep the budget fractions (2 %, 5 %, 10 %) and derive the rate: rate = fraction × SLO window ÷ long window. Alerts fire only when both windows exceed the rate.
8. **Low-traffic services.** When a single failure can exceed the threshold (10 requests an hour make one failure a 10 % error rate), do at least one of: add synthetic traffic, alert on an aggregate of related services, require a minimum number of failed events, or lengthen the window or lower the target. Do not silence the alert instead.
9. **Every page is routed and documented.** Each paging alert has an owner, a severity, a runbook link, and a dashboard link, and pages the on-call rotation for the service; tickets go to the owning team's queue. Cause-based alerts page only for imminent, user-visible harm (for example, a disk that will fill within hours).
10. **Rules as code.** SLOs and alert rules live in version control, are generated from one definition per SLO where tooling allows, are reviewed like code, and have tests (for example `promtool test rules`) that replay outage profiles such as the ones in the example.
11. **Review alert quality.** At least quarterly, review every page: was it actionable (precision), did any user-visible incident go without a page (recall), how long did detection and reset take, and change rules or thresholds accordingly.

## Recommended practices

- Use the same SLI definition for alerts, dashboards, and reports, so the numbers people argue about are the numbers that paged them.
- Keep the number of SLOs per service small (one to three); more SLOs mean more alerts and less attention for each.
- Show "budget remaining this window" and "time to exhaustion at the current rate" on the service dashboard; both answer "should we ship this risky change today?".
- For latency, pick thresholds that match bucket boundaries when you choose the SLO, or choose bucket boundaries around the thresholds you need; with OpenTelemetry, set the boundaries with a view or use exponential (native) histograms.
- For services with clear business hours or batch cycles, consider counting events rather than minutes, so quiet periods neither help nor hurt.
- Silence alerts during planned maintenance only with an expiry, and count the planned downtime against the budget unless the SLO document excludes it.
- When an SLO is consistently exceeded by a wide margin, consider whether users would notice a lower target; spare budget can be spent on faster releases or experiments.

## Implementation examples

The tested [reliability example](../examples/reliability/README.md) implements the Workbook rules over per-minute counts. A rule fires only when both of its windows burn faster than its rate, and a page outranks a ticket:

```python
WORKBOOK_RULES = (
    BurnRule(Severity.PAGE, 1 * HOUR, 5 * MINUTE, 14.4),
    BurnRule(Severity.PAGE, 6 * HOUR, 30 * MINUTE, 6.0),
    BurnRule(Severity.TICKET, 72 * HOUR, 6 * HOUR, 1.0),
)

def evaluate(log, slo, rules=WORKBOOK_RULES):
    fired = Severity.NONE
    for rule in rules:
        long_rate = burn_rate(*log.window(rule.long_window), slo)
        short_rate = burn_rate(*log.window(rule.short_window), slo)
        if long_rate > rule.rate and short_rate > rule.rate:
            if rule.severity is Severity.PAGE:
                return Severity.PAGE
            fired = rule.severity
    return fired
```

Its tests replay outage profiles against a 99.9 % SLO with three days of clean history. A full outage pages in the first minute and 10 % errors page at minute 9. Half a minute of full outage spends too little budget to page. After a 10-minute outage, the page clears 30 minutes after the last error (the 6-hour rule's short window) and leaves a ticket that clears 6 hours after it. A steady 0.2 % error rate (twice the budget rate) opens a ticket after 36 hours and never pages.

The same rules in Prometheus, for a service exporting the OpenTelemetry HTTP histogram. This sketch is not executed in this repository; adapt the metric and label names to what your exporter produces and test the rules with `promtool test rules`:

```yaml
groups:
  - name: checkout-availability-slo
    rules:
      - record: job:slo_errors_per_request:ratio_rate1h
        expr: |
          sum by (job) (rate(http_server_request_duration_seconds_count{job="checkout", http_response_status_code=~"5.."}[1h]))
          / sum by (job) (rate(http_server_request_duration_seconds_count{job="checkout"}[1h]))
      # Same recording rule for 5m, 30m, 6h, 3d (and 6h is shared by two alerts).
      - alert: CheckoutErrorBudgetBurn
        expr: |
          (job:slo_errors_per_request:ratio_rate1h{job="checkout"} > (14.4 * 0.001)
            and job:slo_errors_per_request:ratio_rate5m{job="checkout"} > (14.4 * 0.001))
          or
          (job:slo_errors_per_request:ratio_rate6h{job="checkout"} > (6 * 0.001)
            and job:slo_errors_per_request:ratio_rate30m{job="checkout"} > (6 * 0.001))
        labels:
          severity: page
        annotations:
          summary: Checkout is spending its 30-day error budget too fast
          runbook_url: "<link to the checkout error-budget runbook>"
```

A latency SLI read from histogram buckets, where `0.25` must be one of the bucket boundaries:

```promql
sum(rate(http_server_request_duration_seconds_bucket{job="checkout", le="0.25"}[5m]))
/ sum(rate(http_server_request_duration_seconds_count{job="checkout"}[5m]))
```

## Anti-patterns

- Paging on CPU, memory, or a single failed health check while users are unaffected; and not paging when users are affected but every resource graph looks normal.
- A single-window threshold such as "error rate above 1 % for 5 minutes": it pages on brief blips that spend little budget and misses slow burns that spend all of it.
- Averaging latency, or averaging p99 values across instances; computing an SLI from a percentile that the histogram cannot resolve.
- An SLO of 100 %, or one tighter than the dependencies it relies on can deliver.
- SLOs that nobody reviews, with no budget policy, or that are reported but never change a decision.
- Alerts without runbooks, owners, or a clear action; alerts everyone has learned to ignore.
- Raw URL paths, user IDs, or request IDs as metric labels (unbounded cardinality).

## Security considerations

Metric labels and alert annotations are widely visible and long-lived: never put personal data, secrets, tokens, or full URLs with query strings in them. Restrict who can edit alert rules and silences, and log changes, because silencing an alert can hide an attack as well as an outage. Synthetic probes that exercise authenticated paths use dedicated test accounts with least privilege.

## Performance considerations

Precompute long windows with recording rules instead of evaluating 3-day ranges in every alert. Keep label sets small; each extra label value multiplies the number of series. Explicit-bucket histograms cost one series per bucket per label combination; native histograms reduce that cost and remove the need to choose boundaries in advance.

## Testing requirements

- Unit tests for alert rules that replay at least: a full outage, a partial outage, a brief blip below the paging budget, a slow burn, recovery (to measure reset time), and a period without traffic.
- A test that latency SLIs use thresholds that are bucket boundaries.
- After each significant incident, check whether the alerts fired as the rules intended and how long detection took.

## AI agent instructions

Before changing alerts or SLOs, read the service's SLO document and existing rules. Do not invent SLO targets: propose them with the evidence (current performance, user expectations) and mark them for owner approval. When adding an alert, state whether it pages or opens a ticket, its expected detection and reset time, and its runbook. Do not add high-cardinality labels. Do not silence or delete alerts to make a deployment pass.

## Verification checklist

- [ ] Each SLI is a ratio of good to valid events with written definitions, measured close to the user.
- [ ] Latency SLIs come from histograms with thresholds on bucket boundaries; no averaged percentiles.
- [ ] Each SLO has a window, a rationale, an owner, and an SLO document.
- [ ] An error budget policy exists and was agreed by the people who decide on releases.
- [ ] Paging uses two-window burn-rate rules; slow burns open tickets.
- [ ] Low-traffic services have a documented approach.
- [ ] Every page has an owner, runbook, and dashboard; rules are in version control with tests.
- [ ] Alert quality is reviewed at least quarterly.

## References

- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) (burn rates, windows, precision, recall, detection and reset time, low-traffic services; checked 2026-12-07)
- [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/), [Example SLO document](https://sre.google/workbook/slo-document), and [Example error budget policy](https://sre.google/workbook/error-budget-policy/) (checked 2026-12-07)
- [Google SRE book: Service Level Objectives](https://sre.google/sre-book/service-level-objectives/)
- [OpenTelemetry semantic conventions for HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) (version 1.45.0; checked 2026-12-07)
- [Prometheus 3.8.0 release announcement](https://groups.google.com/g/prometheus-announce/c/NqC1FhcgA-s) and [native histograms specification](https://prometheus.io/docs/specs/native_histograms/) (checked 2026-12-07)
- [Kubernetes v1.37: native histograms graduate to beta](https://kubernetes.io/blog/2026/09/11/kubernetes-v1-37-native-histograms-beta/)
- [Sloth](https://github.com/slok/sloth) and [OpenSLO](https://github.com/OpenSLO/OpenSLO) (SLO definitions and generated burn-rate rules)

## Last reviewed

2026-12-07. Sources checked on that date. Review again when OpenTelemetry changes the HTTP metric conventions, when the metrics backend changes its histogram support, and after any incident where alerts fired late, did not fire, or paged without need.
