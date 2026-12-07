from __future__ import annotations

import base64

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from dnslab import dkim_keys
from dnslab.records import Records
from tests.conftest import MakeRecords

MESSAGE = (
    b"From: Billing <billing@example.org>\r\n"
    b"To: customer@example.net\r\n"
    b"Subject: Your invoice\r\n"
    b"Date: Mon, 07 Dec 2026 10:00:00 +0000\r\n"
    b"Message-ID: <invoice-1@example.org>\r\n"
    b"\r\n"
    b"Amount due: 120.00 USD\r\n"
)


def _publish(make_records: MakeRecords, key_record: str) -> Records:
    # TXT strings are limited to 255 bytes, so long keys are split into several strings.
    chunks = " ".join(f'"{key_record[i : i + 200]}"' for i in range(0, len(key_record), 200))
    return make_records(("example.org.", f"sel2026._domainkey TXT {chunks}\n"))


@pytest.fixture(scope="module")
def rsa_2048() -> tuple[bytes, str]:
    return dkim_keys.generate_rsa(2048)


def _signed(private_pem: bytes) -> bytes:
    header = dkim_keys.sign(
        MESSAGE, domain="example.org", selector="sel2026", private_pem=private_pem
    )
    return header + MESSAGE


def test_a_2048_bit_key_signs_and_verifies(
    make_records: MakeRecords, rsa_2048: tuple[bytes, str]
) -> None:
    private_pem, record = rsa_2048
    records = _publish(make_records, record)
    assert dkim_keys.check_key_record(record) == []
    assert dkim_keys.verify(_signed(private_pem), records)


@pytest.mark.parametrize(
    ("original", "altered"),
    [(b"Amount due: 120.00 USD", b"Amount due: 920.00 USD"), (b"Your invoice", b"Urgent: pay now")],
    ids=["body", "subject"],
)
def test_any_change_to_signed_content_fails_verification(
    make_records: MakeRecords, rsa_2048: tuple[bytes, str], original: bytes, altered: bytes
) -> None:
    private_pem, record = rsa_2048
    tampered = _signed(private_pem).replace(original, altered)
    assert not dkim_keys.verify(tampered, _publish(make_records, record))


def test_a_revoked_key_fails_every_signature(
    make_records: MakeRecords, rsa_2048: tuple[bytes, str]
) -> None:
    private_pem, _ = rsa_2048
    revoked = "v=DKIM1; k=rsa; p="
    assert not dkim_keys.verify(_signed(private_pem), _publish(make_records, revoked))
    assert dkim_keys.check_key_record(revoked) == [
        "key revoked (empty p=): every signature with this selector fails"
    ]


def test_a_1024_bit_key_verifies_but_is_reported_as_weak(make_records: MakeRecords) -> None:
    private_pem, record = dkim_keys.generate_rsa(1024)
    assert dkim_keys.verify(_signed(private_pem), _publish(make_records, record))
    assert dkim_keys.check_key_record(record) == ["RSA key of 1024 bits: use 2048"]


def test_a_key_below_1024_bits_is_rejected() -> None:
    # cryptography refuses to generate such keys; build the public half directly.
    modulus = (1 << 511) | 0x10001
    public = rsa.RSAPublicNumbers(65537, modulus).public_key()
    der = public.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    record = f"v=DKIM1; k=rsa; p={base64.b64encode(der).decode()}"
    assert dkim_keys.check_key_record(record) == ["RSA key of 512 bits: verifiers reject it"]


@pytest.mark.parametrize(
    ("suffix", "problem"),
    [
        ("; h=sha1", "h= excludes sha256; rsa-sha1 must not be used (RFC 8301)"),
        ("; t=y", "t=y (testing): some verifiers treat failures as unsigned"),
    ],
)
def test_risky_key_record_flags_are_reported(
    rsa_2048: tuple[bytes, str], suffix: str, problem: str
) -> None:
    assert dkim_keys.check_key_record(rsa_2048[1] + suffix) == [problem]


def test_an_ed25519_key_record_is_well_formed() -> None:
    record = dkim_keys.generate_ed25519()
    assert dkim_keys.check_key_record(record) == []
    assert len(record) < 100  # short enough for one TXT string, unlike RSA 2048
