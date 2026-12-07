import pytest

from paylab.money import Money
from paylab.payment import (
    InvalidTransition,
    Payment,
    PaymentError,
    RefundConflict,
    RefundExceedsCapture,
    Status,
)


def usd(text: str) -> Money:
    return Money.parse(text, "USD")


def captured(amount: str = "100.00") -> Payment:
    payment = Payment("pay_1", usd(amount))
    payment.authorize()
    payment.capture()
    return payment


def test_happy_path_with_a_challenge() -> None:
    payment = Payment("pay_1", usd("100.00"))
    payment.require_action()
    payment.authorize()
    payment.capture()
    assert payment.status is Status.CAPTURED
    assert payment.captured == usd("100.00")


def test_partial_capture_releases_the_rest() -> None:
    payment = Payment("pay_1", usd("100.00"))
    payment.authorize()
    payment.capture(usd("60.00"))
    assert payment.captured == usd("60.00")
    with pytest.raises(InvalidTransition):
        payment.capture(usd("40.00"))


def test_capture_cannot_exceed_the_authorization() -> None:
    payment = Payment("pay_1", usd("100.00"))
    payment.authorize(usd("80.00"))  # partial authorization
    with pytest.raises(PaymentError):
        payment.capture(usd("100.00"))


def test_steps_out_of_order_are_refused() -> None:
    payment = Payment("pay_1", usd("100.00"))
    with pytest.raises(InvalidTransition):
        payment.capture()
    payment.authorize()
    payment.cancel()
    with pytest.raises(InvalidTransition):
        payment.capture()
    with pytest.raises(PaymentError):
        Payment("pay_2", usd("0.00"))


def test_refunds_are_bounded_by_the_captured_amount() -> None:
    payment = captured()
    payment.refund("re_1", usd("30.00"))
    payment.refund("re_2", usd("70.00"))
    assert payment.refundable == usd("0.00")
    with pytest.raises(RefundExceedsCapture):
        payment.refund("re_3", usd("0.01"))


def test_refund_is_bounded_by_a_partial_capture() -> None:
    payment = Payment("pay_1", usd("100.00"))
    payment.authorize()
    payment.capture(usd("60.00"))
    with pytest.raises(RefundExceedsCapture):
        payment.refund("re_1", usd("60.01"))


def test_refund_retry_with_the_same_id_does_not_refund_twice() -> None:
    payment = captured()
    first = payment.refund("re_1", usd("30.00"))
    assert payment.refund("re_1", usd("30.00")) is first
    assert payment.refunded == usd("30.00")
    with pytest.raises(RefundConflict):
        payment.refund("re_1", usd("31.00"))


def test_refund_before_capture_is_refused() -> None:
    payment = Payment("pay_1", usd("100.00"))
    payment.authorize()
    with pytest.raises(InvalidTransition):
        payment.refund("re_1", usd("1.00"))


def test_duplicate_and_late_events_are_ignored() -> None:
    payment = Payment("pay_1", usd("100.00"))
    assert payment.apply_event(Status.AUTHORIZED)
    assert not payment.apply_event(Status.AUTHORIZED)  # redelivered
    assert payment.apply_event(Status.CAPTURED)
    assert not payment.apply_event(Status.REQUIRES_ACTION)  # arrived late
    assert not payment.apply_event(Status.AUTHORIZED)  # arrived late
    assert payment.status is Status.CAPTURED


def test_challenge_event_after_authorization_is_ignored() -> None:
    payment = Payment("pay_1", usd("100.00"))
    assert payment.apply_event(Status.AUTHORIZED)
    assert not payment.apply_event(Status.REQUIRES_ACTION)
    assert payment.status is Status.AUTHORIZED


def test_capture_event_implies_a_missed_authorization() -> None:
    payment = Payment("pay_1", usd("100.00"))
    assert payment.apply_event(Status.CAPTURED, usd("100.00"))
    assert payment.authorized == usd("100.00")
    assert payment.captured == usd("100.00")


def test_conflicting_final_states_need_a_person() -> None:
    payment = Payment("pay_1", usd("100.00"))
    payment.apply_event(Status.CAPTURED)
    with pytest.raises(InvalidTransition):
        payment.apply_event(Status.FAILED)


def test_failure_records_a_reason() -> None:
    payment = Payment("pay_1", usd("100.00"))
    payment.apply_event(Status.FAILED)
    assert payment.status is Status.FAILED
    assert payment.failure_reason == "reported by provider"
    with pytest.raises(InvalidTransition):
        payment.authorize()
