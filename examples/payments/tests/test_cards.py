import pytest

from paylab.cards import luhn_valid, mask, redact

# Public test numbers published by payment providers; none can be charged.
TEST_PANS = ["4242424242424242", "4111111111111111", "5555555555554444", "378282246310005"]


@pytest.mark.parametrize("pan", TEST_PANS)
def test_published_test_numbers_pass_luhn(pan: str) -> None:
    assert luhn_valid(pan)


@pytest.mark.parametrize(
    "number", ["4242424242424241", "42424242424", "42424242424242424242", "4242a24242424242", ""]
)
def test_wrong_check_digit_length_or_characters_fail(number: str) -> None:
    assert not luhn_valid(number)


def test_mask_shows_only_the_last_four() -> None:
    assert mask("4242 4242 4242 4242") == "****4242"
    assert mask("3782-822463-10005") == "****0005"
    with pytest.raises(ValueError, match="not a card number"):
        mask("1234")


def test_redact_masks_card_numbers_in_free_text() -> None:
    text = "charge failed card=4242424242424242 retry with 5555 5555 5555 4444"
    assert redact(text) == "charge failed card=****4242 retry with ****4444"


def test_redact_leaves_non_card_numbers_alone() -> None:
    text = "order 100200300400 phone +507 6000-0000 ref 4242424242424241"
    assert redact(text) == text


def test_redact_does_not_cut_into_longer_digit_runs() -> None:
    # The last 19 digits of this run pass Luhn, but the run is not a card number.
    long_run = "000000000" + "4242424242424242"
    assert redact(long_run) == long_run
