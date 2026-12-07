"""W3C Trace Context at the trust boundary.

A trusted caller (another service of ours, behind authentication) continues its
trace and its sampling decision. An untrusted caller (the internet) cannot choose
our trace ids or force sampling: we start a new trace and keep a link to theirs,
so support can still correlate the two. Trace context is never identity.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.trace import Link, SpanContext
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

PROPAGATOR = TraceContextTextMapPropagator()
TRACE_HEADERS = ("traceparent", "tracestate")
MAX_TRACESTATE_CHARS = 512


@dataclass(frozen=True)
class Inbound:
    context: Context
    links: tuple[Link, ...]
    continued: bool


def remote_span_context(headers: Mapping[str, str]) -> SpanContext:
    """The caller's span context, or an invalid one. Header names are case-insensitive."""
    carrier = {
        name.lower(): value for name, value in headers.items() if name.lower() in TRACE_HEADERS
    }
    if len(carrier.get("tracestate", "")) > MAX_TRACESTATE_CHARS:
        del carrier["tracestate"]
    return trace.get_current_span(PROPAGATOR.extract(carrier)).get_span_context()


def inbound(headers: Mapping[str, str], *, trusted: bool) -> Inbound:
    remote = remote_span_context(headers)
    if not remote.is_valid:
        return Inbound(context=Context(), links=(), continued=False)
    if trusted:
        return Inbound(
            context=trace.set_span_in_context(trace.NonRecordingSpan(remote)),
            links=(),
            continued=True,
        )
    return Inbound(context=Context(), links=(Link(remote),), continued=False)


def inject(carrier: dict[str, str]) -> dict[str, str]:
    """Write the current span's context into outgoing headers or a message."""
    PROPAGATOR.inject(carrier)
    return carrier
