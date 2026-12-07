import logging

import pytest

from errs.redact import RedactingFilter, redact


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("login failed password=hunter2 user=ana", "login failed password=[REDACTED] user=ana"),
        ("api_key: 'sk_live_51'", "api_key: [REDACTED]"),
        ('{"token": "abc.def", "id": 3}', '{"token": [REDACTED], "id": 3}'),
        ("Authorization: Bearer eyJhbGciOi.x.y", "Authorization: Bearer [REDACTED]"),
        (
            "connect postgresql://app:s3cr3t@db:5432/shop",
            "connect postgresql://app:[REDACTED]@db:5432/shop",
        ),
        ("card 4111 1111 1111 1111 declined", "card [CARD] declined"),
        ("card 4111-1111-1111-1111", "card [CARD]"),
    ],
)
def test_secrets_and_card_numbers_are_removed(text: str, expected: str) -> None:
    assert redact(text) == expected


def test_ordinary_long_numbers_are_kept() -> None:
    assert redact("order 1234567890123 shipped") == "order 1234567890123 shipped"


def test_the_filter_redacts_messages_and_tracebacks(caplog: pytest.LogCaptureFixture) -> None:
    caplog.handler.addFilter(RedactingFilter())
    logger = logging.getLogger("errs.test")
    try:
        raise ConnectionError("could not connect to postgresql://app:s3cr3t@db/shop")
    except ConnectionError:
        logger.exception("lookup failed for token=%s", "abc123")
    assert "s3cr3t" not in caplog.text
    assert "abc123" not in caplog.text
    assert "ConnectionError" in caplog.text  # the useful part stays
    assert "Traceback" in caplog.text
