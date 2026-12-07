"""Keep primary account numbers (PANs) out of places they must not reach.

The safest design never lets a PAN touch your systems: a hosted payment page
or provider field collects it and you keep only a token, brand, expiry, and
last four digits. These helpers are the safety net for logs, error reports,
and support tooling, not a replacement for that design.
"""

from __future__ import annotations

import re

# 12 to 19 digits, optionally grouped with single spaces or hyphens, not part
# of a longer digit run.
_CANDIDATE = re.compile(r"(?<!\d)(?:\d[ -]?){11,18}\d(?!\d)")
_SEPARATORS = re.compile(r"[ -]")


def luhn_valid(number: str) -> bool:
    """Check digit test (ISO/IEC 7812) used by card numbers."""
    if not (number.isascii() and number.isdigit()) or not 12 <= len(number) <= 19:
        return False
    total = 0
    for position, character in enumerate(reversed(number)):
        digit = int(character)
        if position % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def mask(pan: str) -> str:
    """Show only the last four digits."""
    digits = _SEPARATORS.sub("", pan)
    if not luhn_valid(digits):
        raise ValueError("not a card number")
    return f"****{digits[-4:]}"


def redact(text: str) -> str:
    """Mask every Luhn-valid card-number-shaped digit run in free text.

    Luhn-invalid runs (order numbers, phone numbers) are left alone; about one
    random run in ten passes Luhn, so some will be masked needlessly, which is
    the safe direction to be wrong in.
    """

    def replace(match: re.Match[str]) -> str:
        digits = _SEPARATORS.sub("", match.group())
        return mask(digits) if luhn_valid(digits) else match.group()

    return _CANDIDATE.sub(replace, text)
