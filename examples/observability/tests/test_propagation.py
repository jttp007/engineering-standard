from __future__ import annotations

import pytest
from opentelemetry import trace

from obs import propagation
from obs.telemetry import Telemetry, build
from tests.conftest import PARENT_ID, TRACE_ID, TRACEPARENT


def test_trusted_caller_continues_the_trace(telemetry: Telemetry) -> None:
    inbound = propagation.inbound({"traceparent": TRACEPARENT}, trusted=True)
    assert inbound.continued
    with telemetry.tracer.start_as_current_span("GET /x", context=inbound.context) as span:
        context = span.get_span_context()
    assert format(context.trace_id, "032x") == TRACE_ID
    [finished] = telemetry.finished_spans()
    assert finished.parent is not None
    assert format(finished.parent.span_id, "016x") == PARENT_ID


def test_untrusted_caller_gets_a_new_trace_with_a_link(telemetry: Telemetry) -> None:
    inbound = propagation.inbound({"traceparent": TRACEPARENT}, trusted=False)
    assert not inbound.continued
    with telemetry.tracer.start_as_current_span(
        "GET /x", context=inbound.context, links=inbound.links
    ) as span:
        context = span.get_span_context()
    assert format(context.trace_id, "032x") != TRACE_ID
    [finished] = telemetry.finished_spans()
    assert finished.parent is None
    assert [format(link.context.trace_id, "032x") for link in finished.links] == [TRACE_ID]


@pytest.mark.parametrize(
    "header",
    [
        f"ff-{TRACE_ID}-{PARENT_ID}-01",  # version 255 is invalid
        f"00-{'0' * 32}-{PARENT_ID}-01",  # all-zero trace id
        f"00-{TRACE_ID}-{'0' * 16}-01",  # all-zero parent id
        f"00-{TRACE_ID.upper()}-{PARENT_ID}-01",  # uppercase hex
        f"00-{TRACE_ID}-{PARENT_ID}-0",  # too short
        f"00-{TRACE_ID}-{PARENT_ID}-01-extra",  # version 00 has exactly four fields
        "not a traceparent",
        "",
    ],
)
@pytest.mark.parametrize("trusted", [True, False])
def test_invalid_traceparent_starts_a_fresh_trace(header: str, trusted: bool) -> None:
    inbound = propagation.inbound({"traceparent": header}, trusted=trusted)
    assert inbound == propagation.Inbound(context=inbound.context, links=(), continued=False)
    assert not trace.get_current_span(inbound.context).get_span_context().is_valid


def test_a_higher_version_is_parsed_and_sent_on_as_version_00(telemetry: Telemetry) -> None:
    header = f"01-{TRACE_ID}-{PARENT_ID}-01-a-future-field"
    inbound = propagation.inbound({"traceparent": header}, trusted=True)
    assert inbound.continued
    with telemetry.tracer.start_as_current_span("GET /x", context=inbound.context):
        outgoing = propagation.inject({})
    assert outgoing["traceparent"].startswith(f"00-{TRACE_ID}-")
    assert len(outgoing["traceparent"]) == 55


def test_header_names_are_case_insensitive() -> None:
    inbound = propagation.inbound({"Traceparent": TRACEPARENT}, trusted=True)
    assert inbound.continued


def test_trusted_tracestate_is_kept_and_oversized_tracestate_dropped() -> None:
    kept = propagation.remote_span_context({"traceparent": TRACEPARENT, "tracestate": "ours=1"})
    assert dict(kept.trace_state) == {"ours": "1"}
    huge = ",".join(f"k{n}={'v' * 20}" for n in range(30))
    assert len(huge) > propagation.MAX_TRACESTATE_CHARS
    dropped = propagation.remote_span_context({"traceparent": TRACEPARENT, "tracestate": huge})
    assert dropped.is_valid
    assert len(dropped.trace_state) == 0


def test_more_than_32_tracestate_members_are_discarded_by_the_sdk() -> None:
    # The W3C draft says to drop the right-most members; this SDK drops the whole list.
    members = ",".join(f"k{n}=v" for n in range(33))
    context = propagation.remote_span_context({"traceparent": TRACEPARENT, "tracestate": members})
    assert context.is_valid
    assert len(context.trace_state) == 0


def test_untrusted_sampled_flag_cannot_force_sampling() -> None:
    quiet = build(service="orders", version="1", environment="test", sample_ratio=0.0)
    try:
        for trusted in (False, True):
            inbound = propagation.inbound({"traceparent": TRACEPARENT}, trusted=trusted)
            with quiet.tracer.start_as_current_span(
                "GET /x", context=inbound.context, links=inbound.links
            ):
                pass
        # Only the trusted caller's sampled flag was honoured (parent-based sampling).
        [kept] = quiet.finished_spans()
        assert format(kept.context.trace_id, "032x") == TRACE_ID
    finally:
        quiet.shutdown()


def test_inject_without_a_current_span_writes_nothing() -> None:
    assert propagation.inject({}) == {}


def test_new_root_traces_set_the_level_2_random_flag(telemetry: Telemetry) -> None:
    with telemetry.tracer.start_as_current_span("root"):
        root = propagation.inject({})["traceparent"]
    inbound = propagation.inbound({"traceparent": TRACEPARENT}, trusted=True)
    with telemetry.tracer.start_as_current_span("child", context=inbound.context):
        continued = propagation.inject({})["traceparent"]
    assert root.endswith("-03")  # sampled and random-trace-id
    assert continued.endswith("-01")  # the caller did not claim a random trace id
