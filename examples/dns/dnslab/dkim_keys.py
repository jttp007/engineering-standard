"""DKIM keys: generate a key pair and its DNS record, check published records, and sign
and verify messages against the offline records (RFC 6376, RFC 8301, RFC 8463)."""

from __future__ import annotations

import base64

import dkim
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

from dnslab.records import Records

MINIMUM_RSA_BITS = 1024  # RFC 8301: verifiers must not accept smaller keys
RECOMMENDED_RSA_BITS = 2048  # RFC 8301 and mailbox providers' guidance


def generate_rsa(bits: int = RECOMMENDED_RSA_BITS) -> tuple[bytes, str]:
    """A private key in PEM and the TXT value to publish at <selector>._domainkey."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    )
    public_der = key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return private_pem, f"v=DKIM1; k=rsa; p={base64.b64encode(public_der).decode()}"


def generate_ed25519() -> str:
    """The TXT value for an Ed25519 key (RFC 8463): the raw 32-byte public key."""
    public = ed25519.Ed25519PrivateKey.generate().public_key()
    raw = public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return f"v=DKIM1; k=ed25519; p={base64.b64encode(raw).decode()}"


def _tags(text: str) -> dict[str, str]:
    tags = {}
    for part in text.split(";"):
        key, separator, value = part.partition("=")
        if separator:
            tags[key.strip().lower()] = "".join(value.split())
    return tags


def check_key_record(text: str) -> list[str]:
    """Problems with a published DKIM key record."""
    tags = _tags(text)
    if tags.get("v", "DKIM1") != "DKIM1":
        return ["v= must be DKIM1 when present"]
    if tags.get("p", None) == "":
        return ["key revoked (empty p=): every signature with this selector fails"]
    if "p" not in tags:
        return ["no public key (p=)"]
    problems = []
    key_type = tags.get("k", "rsa")
    material = base64.b64decode(tags["p"])
    if key_type == "rsa":
        public = serialization.load_der_public_key(material)
        if not isinstance(public, rsa.RSAPublicKey):
            return ["k=rsa but p= is not an RSA key"]
        if public.key_size < MINIMUM_RSA_BITS:
            problems.append(f"RSA key of {public.key_size} bits: verifiers reject it")
        elif public.key_size < RECOMMENDED_RSA_BITS:
            problems.append(f"RSA key of {public.key_size} bits: use {RECOMMENDED_RSA_BITS}")
    elif key_type == "ed25519":
        if len(material) != 32:
            problems.append("an Ed25519 key is 32 raw bytes")
    else:
        problems.append(f"unknown key type k={key_type}")
    if "h" in tags and "sha256" not in tags["h"].split(":"):
        problems.append("h= excludes sha256; rsa-sha1 must not be used (RFC 8301)")
    if "y" in tags.get("t", "").split(":"):
        problems.append("t=y (testing): some verifiers treat failures as unsigned")
    return problems


def sign(message: bytes, *, domain: str, selector: str, private_pem: bytes) -> bytes:
    """The DKIM-Signature header to prepend, signed with rsa-sha256."""
    signature: bytes = dkim.sign(
        message,
        selector.encode(),
        domain.encode(),
        private_pem,
        include_headers=[b"from", b"to", b"subject", b"date", b"message-id"],
    )
    return signature


def verify(message: bytes, records: Records) -> bool:
    """Verify the first DKIM signature using keys from the offline records."""

    def lookup(name: bytes, timeout: int = 5) -> bytes | None:
        texts = records.txt(name.decode().rstrip("."))
        return texts[0].encode() if texts else None

    return bool(dkim.verify(message, dnsfunc=lookup))
