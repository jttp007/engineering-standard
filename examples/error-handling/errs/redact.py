"""Remove secrets and card numbers from text before it is logged.

Exception messages often carry what was passed to the failing call: a
connection string with a password, a token in a header, a card number in a
payload. The filter redacts the message and the formatted traceback of every
log record, so a log line cannot leak what the response hides.
"""

from __future__ import annotations

import logging
import re
import traceback

REDACTED = "[REDACTED]"

_KEY_VALUE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|token)"
    r"(\"?\s*[=:]\s*)('[^']*'|\"[^\"]*\"|[^\s,;&]+)"
)
_BEARER = re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]+")
_URL_PASSWORD = re.compile(r"(://[^:/@\s]+:)[^@\s]+@")
_DIGIT_RUN = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")


def _luhn_valid(digits: str) -> bool:
    total = 0
    for position, char in enumerate(reversed(digits)):
        value = int(char)
        if position % 2 == 1:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def _card(match: re.Match[str]) -> str:
    digits = re.sub(r"[ -]", "", match.group(0))
    return "[CARD]" if _luhn_valid(digits) else match.group(0)


def redact(text: str) -> str:
    text = _KEY_VALUE.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", text)
    text = _BEARER.sub(lambda m: f"{m.group(1)} {REDACTED}", text)
    text = _URL_PASSWORD.sub(lambda m: f"{m.group(1)}{REDACTED}@", text)
    return _DIGIT_RUN.sub(_card, text)


class RedactingFilter(logging.Filter):
    """Attach to handlers so every record is redacted, including its traceback."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = None
        if record.exc_info and record.exc_info[1] is not None:
            formatted = "".join(traceback.format_exception(record.exc_info[1]))
            record.exc_text = redact(formatted.rstrip("\n"))
        if record.stack_info:
            record.stack_info = redact(record.stack_info)
        return True
