import pytest

from paylab.identifiers import (
    PayeeMatch,
    check_payee,
    clabe_check_digit,
    clabe_valid,
    format_iban,
    iban_valid,
    panama_mobile,
)

# Example IBANs widely published as format illustrations (not real accounts).
EXAMPLE_IBANS = ["GB82 WEST 1234 5698 7654 32", "DE89370400440532013000"]


@pytest.mark.parametrize("iban", EXAMPLE_IBANS)
def test_example_ibans_pass_mod_97(iban: str) -> None:
    assert iban_valid(iban)


@pytest.mark.parametrize(
    "iban",
    [
        "GB82 WEST 1234 5698 7654 33",  # one digit changed
        "GB28 WEST 1234 5698 7654 32",  # check digits swapped
        "DE89 3704 0044 0532 0130",  # too short
        "8982370400440532013000",  # no country code
        "",
    ],
)
def test_typing_mistakes_fail_mod_97(iban: str) -> None:
    assert not iban_valid(iban)


def test_iban_print_form_groups_by_four() -> None:
    assert format_iban("gb82west12345698765432") == "GB82 WEST 1234 5698 7654 32"


def test_clabe_control_digit_matches_the_published_example() -> None:
    assert clabe_check_digit("03218000011835971") == 9
    assert clabe_valid("032180000118359719")
    # A weighted sum ending in 0 gives control digit 0, not 10.
    assert clabe_check_digit("0" * 17) == 0
    assert clabe_valid("0" * 18)


@pytest.mark.parametrize(
    "clabe", ["032180000118359718", "032180000118359791", "03218000011835971", "03218000011835971X"]
)
def test_wrong_clabes_fail(clabe: str) -> None:
    assert not clabe_valid(clabe)


def test_clabe_digit_needs_seventeen_digits() -> None:
    with pytest.raises(ValueError, match="17 digits"):
        clabe_check_digit("1234")


@pytest.mark.parametrize("number", ["6123-4567", "+507 6123 4567", "00507 6123-4567", "6123 4567"])
def test_panama_mobile_numbers_normalize_to_one_alias(number: str) -> None:
    assert panama_mobile(number) == "+50761234567"


@pytest.mark.parametrize("number", ["2123-4567", "6123-456", "+1 612 345 6789", "six"])
def test_landlines_short_numbers_and_other_countries_are_refused(number: str) -> None:
    with pytest.raises(ValueError, match="Panamanian mobile"):
        panama_mobile(number)


@pytest.mark.parametrize(
    ("entered", "registered", "expected"),
    [
        ("María José Pérez", "MARIA JOSE PEREZ", PayeeMatch.MATCH),
        ("  maria   jose  perez. ", "María José Pérez", PayeeMatch.MATCH),
        ("Pérez María José", "María José Pérez", PayeeMatch.CLOSE_MATCH),
        ("Maria Jose Peres", "María José Pérez", PayeeMatch.CLOSE_MATCH),
        ("Juan Carlos Gómez", "María José Pérez", PayeeMatch.NO_MATCH),
        ("Mario Pereira", "María José Pérez", PayeeMatch.NO_MATCH),  # similar, not the same
        ("Marta Pérez", "María José Pérez", PayeeMatch.NO_MATCH),
        ("María", "María José Pérez", PayeeMatch.NO_MATCH),
        ("", "María José Pérez", PayeeMatch.NO_MATCH),
    ],
)
def test_payee_name_check(entered: str, registered: str, expected: PayeeMatch) -> None:
    assert check_payee(entered, registered) is expected
