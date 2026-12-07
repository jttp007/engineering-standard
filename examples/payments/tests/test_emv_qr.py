import pytest

from paylab.emv_qr import QrError, build, crc16_ccitt_false, parse

FIELDS = [
    ("00", "01"),  # payload format indicator
    ("52", "0000"),  # merchant category code
    ("53", "986"),  # transaction currency (ISO 4217 numeric)
    ("54", "10.50"),  # amount
    ("58", "BR"),  # country
    ("59", "LOJA EXEMPLO"),  # merchant name
    ("60", "SAO PAULO"),  # merchant city
]


def test_crc_matches_the_catalogue_check_value() -> None:
    # CRC-16/CCITT-FALSE of "123456789" is 0x29B1 in the standard CRC catalogue.
    assert crc16_ccitt_false(b"123456789") == 0x29B1


def test_build_then_parse_round_trips() -> None:
    payload = build(FIELDS)
    assert payload.startswith("000201")
    assert payload[-8:-4] == "6304"
    assert parse(payload) == dict(FIELDS)


def test_changed_amount_fails_the_crc() -> None:
    payload = build(FIELDS)
    tampered = payload.replace("540510.50", "540599.50")
    with pytest.raises(QrError, match="CRC"):
        parse(tampered)


def test_lowercase_crc_is_accepted() -> None:
    payload = build(FIELDS)
    assert parse(payload[:-4] + payload[-4:].lower()) == dict(FIELDS)


@pytest.mark.parametrize(
    "payload",
    ["", "000201", "0002016304FFFF"],
)
def test_malformed_payloads_are_refused(payload: str) -> None:
    with pytest.raises(QrError):
        parse(payload)


def test_truncated_and_duplicate_fields_are_refused() -> None:
    truncated = "000201" + "5910SHORT" + "6304"
    with pytest.raises(QrError, match="truncated"):
        parse(truncated + f"{crc16_ccitt_false(truncated.encode()):04X}")
    duplicated = "000201" + "5403986" + "5403840" + "6304"
    with pytest.raises(QrError, match="duplicate"):
        parse(duplicated + f"{crc16_ccitt_false(duplicated.encode()):04X}")


def test_field_limits_are_enforced_when_building() -> None:
    with pytest.raises(QrError):
        build([("5", "x")])
    with pytest.raises(QrError):
        build([("59", "x" * 100)])
    with pytest.raises(QrError):
        build([("59", "")])
