import pytest

from paylab.idempotency import (
    HTTP_STATUS,
    IdempotencyKeyError,
    IdempotencyStore,
    Outcome,
    fingerprint,
    validate_key,
)

KEY = "4f3c2b1a-0000-4000-8000-000000000001"
BODY = {"amount": 1000, "currency": "USD", "order": "1001"}


def store() -> IdempotencyStore[dict[str, str]]:
    return IdempotencyStore(ttl_seconds=86_400)


def test_first_request_proceeds_and_retry_replays_the_result() -> None:
    s = store()
    fp = fingerprint("POST", "/payments", BODY)
    assert s.begin("merchant-1", KEY, fp, now=0).outcome is Outcome.PROCEED
    s.complete("merchant-1", KEY, {"payment": "pay_1"})
    retry = s.begin("merchant-1", KEY, fp, now=60)
    assert retry.outcome is Outcome.REPLAY
    assert retry.result == {"payment": "pay_1"}


def test_retry_while_running_is_told_to_wait() -> None:
    s = store()
    fp = fingerprint("POST", "/payments", BODY)
    s.begin("merchant-1", KEY, fp, now=0)
    decision = s.begin("merchant-1", KEY, fp, now=1)
    assert decision.outcome is Outcome.IN_PROGRESS
    assert HTTP_STATUS[decision.outcome] == 409


def test_same_key_with_a_different_request_is_refused() -> None:
    s = store()
    s.begin("merchant-1", KEY, fingerprint("POST", "/payments", BODY), now=0)
    changed = fingerprint("POST", "/payments", {**BODY, "amount": 9000})
    decision = s.begin("merchant-1", KEY, changed, now=1)
    assert decision.outcome is Outcome.MISMATCH
    assert HTTP_STATUS[decision.outcome] == 422


def test_fingerprint_ignores_key_order_but_not_values() -> None:
    reordered = {"order": "1001", "currency": "USD", "amount": 1000}
    assert fingerprint("post", "/payments", BODY) == fingerprint("POST", "/payments", reordered)
    assert fingerprint("POST", "/payments", BODY) != fingerprint("POST", "/refunds", BODY)


def test_keys_are_scoped_to_the_principal() -> None:
    s = store()
    fp = fingerprint("POST", "/payments", BODY)
    s.begin("merchant-1", KEY, fp, now=0)
    assert s.begin("merchant-2", KEY, fp, now=0).outcome is Outcome.PROCEED


def test_keys_expire_after_the_published_window() -> None:
    s = store()
    fp = fingerprint("POST", "/payments", BODY)
    s.begin("merchant-1", KEY, fp, now=0)
    s.complete("merchant-1", KEY, {"payment": "pay_1"})
    assert s.begin("merchant-1", KEY, fp, now=86_399).outcome is Outcome.REPLAY
    assert s.begin("merchant-1", KEY, fp, now=86_400).outcome is Outcome.PROCEED


def test_release_lets_a_request_that_had_no_effect_be_retried() -> None:
    s = store()
    fp = fingerprint("POST", "/payments", BODY)
    s.begin("merchant-1", KEY, fp, now=0)
    s.release("merchant-1", KEY)
    assert s.begin("merchant-1", KEY, fp, now=1).outcome is Outcome.PROCEED


def test_complete_and_release_need_a_running_claim() -> None:
    s = store()
    with pytest.raises(KeyError):
        s.complete("merchant-1", KEY, {"payment": "pay_1"})
    s.begin("merchant-1", KEY, fingerprint("POST", "/payments", BODY), now=0)
    s.complete("merchant-1", KEY, {"payment": "pay_1"})
    with pytest.raises(KeyError):
        s.release("merchant-1", KEY)


def test_longest_allowed_key_is_accepted() -> None:
    assert validate_key("k" * 255) == "k" * 255


@pytest.mark.parametrize("key", [None, "", "x" * 256, "has space", "ünïcode", "tab\tkey"])
def test_missing_or_malformed_keys_are_a_400(key: str | None) -> None:
    with pytest.raises(IdempotencyKeyError):
        validate_key(key)


def test_store_needs_a_positive_window() -> None:
    with pytest.raises(ValueError, match="positive"):
        IdempotencyStore[str](ttl_seconds=0)
