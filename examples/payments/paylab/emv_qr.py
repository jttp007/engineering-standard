"""EMVCo merchant-presented QR payloads (the format behind Pix's BR Code and
other national QR schemes).

A payload is a sequence of ID-length-value fields: a two-digit ID, a two-digit
length, and the value. The last field, ID 63, holds a CRC-16/CCITT-FALSE of
everything before it, including the characters "6304". A scanner must reject a
payload whose CRC does not match before showing the payer any amount or name.
"""

from __future__ import annotations


class QrError(ValueError):
    """The payload is malformed or its CRC does not match."""


def crc16_ccitt_false(data: bytes) -> int:
    """CRC-16 with polynomial 0x1021, initial value 0xFFFF, no reflection."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def _field(tag: str, value: str) -> str:
    if len(tag) != 2 or not tag.isdigit():
        raise QrError(f"bad field ID {tag!r}")
    if not 0 < len(value) <= 99:
        raise QrError(f"field {tag} must be 1-99 characters")
    return f"{tag}{len(value):02d}{value}"


def build(fields: list[tuple[str, str]]) -> str:
    """Join fields in order and append the CRC field."""
    body = "".join(_field(tag, value) for tag, value in fields) + "6304"
    return f"{body}{crc16_ccitt_false(body.encode('utf-8')):04X}"


def parse(payload: str) -> dict[str, str]:
    """Split a payload into fields after checking its CRC. Duplicate IDs are refused."""
    if len(payload) < 8 or payload[-8:-4] != "6304":
        raise QrError("payload must end with the CRC field 63")
    expected = crc16_ccitt_false(payload[:-4].encode("utf-8"))
    if payload[-4:].upper() != f"{expected:04X}":
        raise QrError("CRC mismatch")
    fields: dict[str, str] = {}
    position = 0
    body = payload[:-8]
    while position < len(body):
        tag, length_text = body[position : position + 2], body[position + 2 : position + 4]
        if not (tag.isdigit() and length_text.isdigit()):
            raise QrError(f"malformed field at position {position}")
        length = int(length_text)
        value = body[position + 4 : position + 4 + length]
        if len(value) != length:
            raise QrError(f"field {tag} is truncated")
        if tag in fields:
            raise QrError(f"duplicate field {tag}")
        fields[tag] = value
        position += 4 + length
    return fields
