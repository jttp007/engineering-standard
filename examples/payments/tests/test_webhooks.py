import hashlib
import hmac

import pytest

from paylab.webhooks import EventInbox, SignatureError, sign, verify

SECRET = b"whsec_test_only_not_a_real_secret"
OLD_SECRET = b"whsec_previous_secret_being_rotated"
BODY = b'{"id":"evt_1","type":"payment_intent.succeeded","data":{"amount":1000}}'
NOW = 1_798_765_432


def test_valid_signature_verifies_and_returns_the_timestamp() -> None:
    header = sign(BODY, SECRET, NOW)
    assert verify(BODY, header, [SECRET], now=NOW + 10) == NOW


def test_signature_matches_the_documented_construction() -> None:
    expected = hmac.new(SECRET, f"{NOW}.".encode() + BODY, hashlib.sha256).hexdigest()
    assert sign(BODY, SECRET, NOW) == f"t={NOW},v1={expected}"


def test_any_change_to_the_raw_body_fails() -> None:
    header = sign(BODY, SECRET, NOW)
    reserialized = b'{"id": "evt_1", "type": "payment_intent.succeeded", "data": {"amount": 1000}}'
    with pytest.raises(SignatureError):
        verify(reserialized, header, [SECRET], now=NOW)
    with pytest.raises(SignatureError):
        verify(BODY.replace(b"1000", b"9000"), header, [SECRET], now=NOW)


def test_wrong_secret_fails() -> None:
    with pytest.raises(SignatureError):
        verify(BODY, sign(BODY, b"someone-else", NOW), [SECRET], now=NOW)


def test_old_deliveries_are_refused_as_replays() -> None:
    header = sign(BODY, SECRET, NOW)
    assert verify(BODY, header, [SECRET], now=NOW + 300) == NOW
    with pytest.raises(SignatureError, match="tolerance"):
        verify(BODY, header, [SECRET], now=NOW + 301)
    with pytest.raises(SignatureError, match="tolerance"):
        verify(BODY, header, [SECRET], now=NOW - 301)


def test_tolerance_of_zero_is_refused_because_it_disables_the_check() -> None:
    with pytest.raises(ValueError, match="positive"):
        verify(BODY, sign(BODY, SECRET, NOW), [SECRET], now=NOW, tolerance=0)


def test_rotation_accepts_either_active_secret() -> None:
    old_header = sign(BODY, OLD_SECRET, NOW)
    assert verify(BODY, old_header, [SECRET, OLD_SECRET], now=NOW) == NOW
    # During rotation the sender adds one v1 per active secret.
    new_mac = sign(BODY, SECRET, NOW).split("v1=")[1]
    both = f"{old_header},v1={new_mac}"
    assert verify(BODY, both, [SECRET], now=NOW) == NOW


def test_unknown_entries_and_v0_are_ignored_not_trusted() -> None:
    real = sign(BODY, SECRET, NOW)
    header = f"{real},v0=deadbeef,secret=whsec_****PzVt,destination=we_123,payload=a25aefc6"
    assert verify(BODY, header, [SECRET], now=NOW) == NOW
    # Even a correct MAC under another scheme name is not accepted.
    v1_mac = real.split("v1=")[1]
    with pytest.raises(SignatureError):
        verify(BODY, f"t={NOW},v0={v1_mac}", [SECRET], now=NOW)


def test_repeated_timestamp_is_ambiguous_and_refused() -> None:
    real = sign(BODY, SECRET, NOW)
    with pytest.raises(SignatureError, match="malformed"):
        verify(BODY, f"{real},t={NOW}", [SECRET], now=NOW)


@pytest.mark.parametrize(
    "header",
    [
        "",
        "v1=abc",
        f"t={NOW}",
        f"t=abc,v1={'0' * 64}",
        f"t=²,v1={'0' * 64}",
        f"t={NOW},v1=éé",
    ],
)
def test_malformed_headers_fail_closed(header: str) -> None:
    with pytest.raises(SignatureError):
        verify(BODY, header, [SECRET], now=NOW)


def test_inbox_processes_each_event_once() -> None:
    inbox = EventInbox()
    assert inbox.first_delivery("evt_1")
    assert not inbox.first_delivery("evt_1")
    assert inbox.first_delivery("evt_2")
    with pytest.raises(ValueError, match="required"):
        inbox.first_delivery("")
