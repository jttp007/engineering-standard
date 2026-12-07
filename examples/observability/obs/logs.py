"""Structured JSON logs correlated with traces, with redaction, and separate audit events.

Every record has the same top-level fields; event-specific fields go in ``fields``
and cannot overwrite them. Sensitive keys are redacted at any depth, and bearer
tokens and URL query values are removed from text. Audit events go to their own
logger with required fields, so diagnostic log levels and sampling never drop them.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from opentelemetry import trace

REDACTED = "[REDACTED]"
SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "password",
        "secret",
        "token",
        "access_token",
        "refresh_token",
        "api_key",
        "x-api-key",
        "card_number",
    }
)
_BEARER = re.compile(r"(?i)\bbearer\s+[a-z0-9._~+/=-]+")
_KEY_VALUE = re.compile(r"(?i)\b(password|secret|token|api_key)=[^\s&;,]+")
_URL_CREDENTIALS = re.compile(r"(://[^:/@\s]+:)[^@\s]+@")

AUDIT_OUTCOMES = frozenset({"success", "failure", "denied"})
RESERVED = frozenset(
    {
        "timestamp",
        "severity",
        "logger",
        "service.name",
        "deployment.environment.name",
        "event.name",
        "message",
        "trace_id",
        "span_id",
        "trace_flags",
        "exception.type",
        "exception.message",
        "exception.stacktrace",
    }
)


def scrub_text(text: str) -> str:
    text = _BEARER.sub(f"Bearer {REDACTED}", text)
    text = _URL_CREDENTIALS.sub(lambda match: f"{match.group(1)}{REDACTED}@", text)
    return _KEY_VALUE.sub(lambda match: f"{match.group(1)}={REDACTED}", text)


def scrub(value: Any, key: str = "") -> Any:
    if key.lower() in SENSITIVE_KEYS:
        return REDACTED
    if isinstance(value, Mapping):
        return {str(k): scrub(v, str(k)) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [scrub(item) for item in value]
    if isinstance(value, str):
        return scrub_text(value)
    return value


def safe_target(target: str) -> str:
    """A path for logs and spans: query parameter names kept, values redacted."""
    parts = urlsplit(target)
    if not parts.query:
        return parts.path
    names = "&".join(f"{name}={REDACTED}" for name, _ in parse_qsl(parts.query, True))
    return f"{parts.path}?{names}"


class JsonFormatter(logging.Formatter):
    def __init__(self, *, service: str, environment: str) -> None:
        super().__init__()
        self._service = service
        self._environment = environment

    def format(self, record: logging.LogRecord) -> str:
        document: dict[str, Any] = {}
        fields = getattr(record, "fields", None)
        if isinstance(fields, Mapping):
            document.update(
                {key: value for key, value in scrub(fields).items() if key not in RESERVED}
            )
        document.update(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(
                    timespec="milliseconds"
                ),
                "severity": record.levelname,
                "logger": record.name,
                "service.name": self._service,
                "deployment.environment.name": self._environment,
                "event.name": getattr(record, "event", "log"),
                "message": scrub_text(record.getMessage()),
            }
        )
        span_context = trace.get_current_span().get_span_context()
        if span_context.is_valid:
            document["trace_id"] = format(span_context.trace_id, "032x")
            document["span_id"] = format(span_context.span_id, "016x")
            document["trace_flags"] = format(int(span_context.trace_flags), "02x")
        if record.exc_info and record.exc_info[1] is not None:
            error = record.exc_info[1]
            document["exception.type"] = type(error).__qualname__
            document["exception.message"] = scrub_text(str(error))
            document["exception.stacktrace"] = scrub_text(self.formatException(record.exc_info))
        return json.dumps(document, sort_keys=True, default=str)


def event(logger: logging.Logger, level: int, name: str, message: str, /, **fields: Any) -> None:
    logger.log(level, message, extra={"event": name, "fields": fields})


def audit(
    logger: logging.Logger,
    *,
    actor: str,
    action: str,
    resource: str,
    tenant: str,
    outcome: str,
    **fields: Any,
) -> None:
    """Who did what to which resource, and the result. Never sampled, never DEBUG."""
    if outcome not in AUDIT_OUTCOMES:
        raise ValueError(f"outcome must be one of {sorted(AUDIT_OUTCOMES)}")
    for name, value in (("actor", actor), ("action", action), ("resource", resource)):
        if not value:
            raise ValueError(f"an audit event needs {name}")
    event(
        logger,
        logging.INFO,
        "audit",
        f"{action} {outcome}",
        actor=actor,
        action=action,
        resource=resource,
        tenant=tenant,
        outcome=outcome,
        **fields,
    )
