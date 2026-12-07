from datetime import timedelta

import pytest

from rel.slo import (
    HOUR,
    MINUTE,
    OTEL_HTTP_BOUNDARIES,
    WORKBOOK_RULES,
    BurnRule,
    RequestLog,
    Severity,
    budget_consumed,
    budget_remaining,
    burn_rate,
    error_budget,
    evaluate,
    fraction_within,
)

SLO = 0.999
PERIOD = timedelta(days=30)
PER_MINUTE = 1000  # requests per minute


def clean_history(minutes: int) -> RequestLog:
    log = RequestLog()
    for _ in range(minutes):
        log.record_minute(PER_MINUTE, PER_MINUTE)
    return log


def run(log: RequestLog, minutes: int, bad_per_minute: int) -> list[Severity]:
    """Record ``minutes`` of traffic and evaluate the alerts after each one."""
    seen = []
    for _ in range(minutes):
        log.record_minute(PER_MINUTE - bad_per_minute, PER_MINUTE)
        seen.append(evaluate(log, SLO))
    return seen


def test_error_budget_is_the_complement_of_the_slo() -> None:
    assert error_budget(0.999) == pytest.approx(0.001)
    assert error_budget(0.99) == pytest.approx(0.01)


@pytest.mark.parametrize("slo", [0, 1, -0.5, 1.5])
def test_slo_must_be_a_fraction_strictly_between_zero_and_one(slo: float) -> None:
    with pytest.raises(ValueError, match="strictly between"):
        error_budget(slo)


def test_burn_rate_is_the_error_ratio_over_the_budget() -> None:
    assert burn_rate(1, 1000, SLO) == pytest.approx(1.0)
    assert burn_rate(144, 10_000, SLO) == pytest.approx(14.4)
    assert burn_rate(0, 0, SLO) == 0.0


@pytest.mark.parametrize(("bad", "total"), [(-1, 10), (11, 10), (0, -1)])
def test_burn_rate_refuses_impossible_counts(bad: int, total: int) -> None:
    with pytest.raises(ValueError, match="bad <= total"):
        burn_rate(bad, total, SLO)


@pytest.mark.parametrize(
    ("rule", "consumed"),
    [(WORKBOOK_RULES[0], 0.02), (WORKBOOK_RULES[1], 0.05), (WORKBOOK_RULES[2], 0.10)],
)
def test_workbook_thresholds_match_the_budget_they_spend(rule: BurnRule, consumed: float) -> None:
    assert budget_consumed(rule.rate, rule.long_window, PERIOD) == pytest.approx(consumed)
    assert rule.short_window == rule.long_window / 12


def test_budget_remaining() -> None:
    assert budget_remaining(999_500, 1_000_000, SLO) == pytest.approx(0.5)
    assert budget_remaining(998_000, 1_000_000, SLO) == pytest.approx(-1.0)
    assert budget_remaining(0, 0, SLO) == 1.0


def test_window_covers_only_the_most_recent_minutes() -> None:
    log = RequestLog()
    log.record_minute(0, 10)  # old outage
    for _ in range(5):
        log.record_minute(10, 10)
    assert log.window(5 * MINUTE) == (0, 50)
    assert log.window(6 * MINUTE) == (10, 60)
    assert log.window(HOUR) == (10, 60)  # shorter history: all of it


def test_window_shorter_than_a_minute_is_refused() -> None:
    log = clean_history(3)
    with pytest.raises(ValueError, match="at least one minute"):
        log.window(timedelta(seconds=30))


def test_record_refuses_more_good_than_total() -> None:
    with pytest.raises(ValueError, match="good <= total"):
        RequestLog().record_minute(11, 10)


def test_quiet_service_does_not_alert() -> None:
    log = clean_history(10)
    assert evaluate(log, SLO) is Severity.NONE
    assert evaluate(RequestLog(), SLO) is Severity.NONE


def test_full_outage_pages_within_the_first_minute() -> None:
    log = clean_history(3 * 24 * 60)
    assert run(log, 1, bad_per_minute=PER_MINUTE) == [Severity.PAGE]


def test_ten_percent_errors_page_within_ten_minutes() -> None:
    # 1h window must exceed 14.4x of 0.1 %: 10 % errors for m minutes gives 100 m / 60.
    log = clean_history(3 * 24 * 60)
    seen = run(log, 10, bad_per_minute=PER_MINUTE // 10)
    first_page = seen.index(Severity.PAGE) + 1
    assert first_page == 9  # 100 * 9 / 60 = 15 > 14.4, 100 * 8 / 60 = 13.3 is not


def test_brief_blip_spending_little_budget_does_not_page() -> None:
    log = clean_history(3 * 24 * 60)
    seen = run(log, 1, bad_per_minute=PER_MINUTE // 2)  # half a minute of full outage
    seen += run(log, 120, bad_per_minute=0)
    assert set(seen) == {Severity.NONE}


def test_page_clears_when_the_longest_short_window_is_clean_and_leaves_a_ticket() -> None:
    log = clean_history(3 * 24 * 60)
    assert run(log, 10, bad_per_minute=PER_MINUTE)[-1] is Severity.PAGE
    after = run(log, 6 * 60, bad_per_minute=0)
    # The 5-minute window clears first, but the 6-hour rule's 30-minute window still sees
    # the outage: the page lasts until 30 minutes after the last bad minute.
    assert after[:29] == [Severity.PAGE] * 29
    assert after[29] is Severity.TICKET
    # The ticket rule's 6-hour short window clears 6 hours after the last bad minute.
    assert after[6 * 60 - 2] is Severity.TICKET
    assert after[6 * 60 - 1] is Severity.NONE


def test_slow_burn_opens_a_ticket_but_never_pages() -> None:
    # 0.2 % errors burns the budget at 2x: it would last 15 days instead of 30.
    log = clean_history(3 * 24 * 60)
    seen = run(log, 40 * 60, bad_per_minute=2)
    assert Severity.PAGE not in seen
    first_ticket = seen.index(Severity.TICKET) + 1
    # The 3-day window averages to more than 1x once the errors span over half of it: 36 hours.
    assert first_ticket == 36 * 60 + 1


def test_errors_within_budget_never_alert() -> None:
    log = clean_history(3 * 24 * 60)
    seen = run(log, 3 * 24 * 60, bad_per_minute=1)  # exactly 1x: spends the budget on time
    assert set(seen) == {Severity.NONE}


def test_no_traffic_is_not_an_outage() -> None:
    log = clean_history(60)
    for _ in range(60):
        log.record_minute(0, 0)
    assert evaluate(log, SLO) is Severity.NONE


def test_latency_sli_reads_buckets_at_or_below_the_threshold() -> None:
    counts = [0] * (len(OTEL_HTTP_BOUNDARIES) + 1)
    counts[OTEL_HTTP_BOUNDARIES.index(0.1)] = 900  # (0.075, 0.1]
    counts[OTEL_HTTP_BOUNDARIES.index(0.25)] = 60  # (0.1, 0.25]
    counts[OTEL_HTTP_BOUNDARIES.index(0.5)] = 30  # (0.25, 0.5]
    counts[-1] = 10  # over 10 s
    assert fraction_within(OTEL_HTTP_BOUNDARIES, counts, 0.1) == pytest.approx(0.90)
    assert fraction_within(OTEL_HTTP_BOUNDARIES, counts, 0.25) == pytest.approx(0.96)
    assert fraction_within(OTEL_HTTP_BOUNDARIES, counts, 0.5) == pytest.approx(0.99)
    assert fraction_within(OTEL_HTTP_BOUNDARIES, counts, 10) == pytest.approx(0.99)


@pytest.mark.parametrize("threshold", [0.3, 0.001, 11, 0.0999])
def test_latency_threshold_must_be_a_bucket_boundary(threshold: float) -> None:
    counts = [1] * (len(OTEL_HTTP_BOUNDARIES) + 1)
    with pytest.raises(ValueError, match="not a bucket boundary"):
        fraction_within(OTEL_HTTP_BOUNDARIES, counts, threshold)


def test_histogram_needs_an_overflow_bucket() -> None:
    with pytest.raises(ValueError, match="overflow"):
        fraction_within(OTEL_HTTP_BOUNDARIES, [1] * len(OTEL_HTTP_BOUNDARIES), 0.1)


def test_empty_histogram_meets_any_latency_objective() -> None:
    counts = [0] * (len(OTEL_HTTP_BOUNDARIES) + 1)
    assert fraction_within(OTEL_HTTP_BOUNDARIES, counts, 0.1) == 1.0
