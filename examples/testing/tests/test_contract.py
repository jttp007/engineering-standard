import pytest

from qa.contract import Direction, Field, breaking_changes, verify

ORDER = {"id": "ord_1", "total": 1250, "currency": "USD", "paid": True, "items": [], "note": None}
BILLING = {"id": "string", "total": "integer", "currency": "string"}  # what billing reads
EMAIL = {"id": "string", "paid": "boolean"}  # what the receipt e-mailer reads


def test_a_real_response_satisfies_each_consumer() -> None:
    assert verify(ORDER, BILLING) == []
    assert verify(ORDER, EMAIL) == []


def test_extra_fields_are_ignored() -> None:
    assert verify({**ORDER, "loyalty_points": 12}, BILLING) == []


def test_removing_a_field_breaks_only_the_consumers_that_read_it() -> None:
    without_paid = {k: v for k, v in ORDER.items() if k != "paid"}
    assert verify(without_paid, BILLING) == []
    assert verify(without_paid, EMAIL) == ["missing field 'paid'"]


def test_type_changes_are_caught_including_booleans_posing_as_numbers() -> None:
    assert verify({**ORDER, "total": "12.50"}, BILLING) == ["field 'total' is not integer"]
    assert verify({**ORDER, "total": True}, BILLING) == ["field 'total' is not integer"]
    assert verify({**ORDER, "paid": 1}, EMAIL) == ["field 'paid' is not boolean"]


def test_unknown_expected_types_are_refused() -> None:
    with pytest.raises(ValueError, match="unknown type"):
        verify(ORDER, {"id": "uuid"})


OLD = {"id": Field("string"), "total": Field("integer"), "note": Field("string", required=False)}


@pytest.mark.parametrize(
    ("new", "direction", "expected"),
    [
        # Responses: the provider may add fields; readers break on removal or weakening.
        ({**OLD, "tax": Field("integer")}, Direction.RESPONSE, []),
        ({**OLD, "note": Field("string")}, Direction.RESPONSE, []),
        (
            {"id": OLD["id"], "note": OLD["note"]},
            Direction.RESPONSE,
            ["removed response field 'total'"],
        ),
        (
            {**OLD, "total": Field("integer", required=False)},
            Direction.RESPONSE,
            ["response field 'total' may now be missing"],
        ),
        (
            {**OLD, "total": Field("string")},
            Direction.RESPONSE,
            ["changed type of 'total' from integer to string"],
        ),
        # Requests: senders break when the provider demands more than before.
        ({**OLD, "tax": Field("integer", required=False)}, Direction.REQUEST, []),
        ({"id": OLD["id"], "total": OLD["total"]}, Direction.REQUEST, []),
        ({**OLD, "tax": Field("integer")}, Direction.REQUEST, ["new required request field 'tax'"]),
        (
            {**OLD, "note": Field("string")},
            Direction.REQUEST,
            ["request field 'note' is now required"],
        ),
        (
            {**OLD, "id": Field("integer")},
            Direction.REQUEST,
            ["changed type of 'id' from string to integer"],
        ),
    ],
)
def test_compatibility_rules_depend_on_the_direction(
    new: dict[str, Field], direction: Direction, expected: list[str]
) -> None:
    assert breaking_changes(OLD, new, direction) == expected
