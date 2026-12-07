"""Account identifiers and payee checks used by bank transfers and instant payments.

Bank-transfer rails identify the payee by an account number with a check digit
(IBAN in Europe and many other countries, CLABE in Mexico) or by an alias such
as a mobile number (Yappy and Xpress in Panama, Bre-B in Colombia, Pix in
Brazil). Check digits catch typing mistakes, not fraud; the payee-name check
is what tells a payer that the account belongs to someone else.
"""

from __future__ import annotations

import difflib
import re
import unicodedata
from enum import StrEnum

_IBAN_SHAPE = re.compile(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}")


def _compact(value: str) -> str:
    return re.sub(r"[\s-]", "", value).upper()


def iban_valid(iban: str) -> bool:
    """ISO 13616 check: move the first four characters to the end, map letters
    to 10-35, and the number modulo 97 must be 1. Country lengths are not
    checked here; use the SWIFT IBAN registry for that."""
    compact = _compact(iban)
    if not _IBAN_SHAPE.fullmatch(compact):
        return False
    rearranged = compact[4:] + compact[:4]
    digits = "".join(str(int(ch, 36)) for ch in rearranged)
    return int(digits) % 97 == 1


def format_iban(iban: str) -> str:
    """Print form: groups of four characters."""
    compact = _compact(iban)
    return " ".join(compact[i : i + 4] for i in range(0, len(compact), 4))


_CLABE_WEIGHTS = (3, 7, 1) * 6


def clabe_check_digit(first17: str) -> int:
    """Control digit of a Mexican CLABE from its first 17 digits."""
    if len(first17) != 17 or not (first17.isascii() and first17.isdigit()):
        raise ValueError("a CLABE has 17 digits before its control digit")
    total = sum((int(d) * w) % 10 for d, w in zip(first17, _CLABE_WEIGHTS, strict=False))
    return (10 - total % 10) % 10


def clabe_valid(clabe: str) -> bool:
    if len(clabe) != 18 or not (clabe.isascii() and clabe.isdigit()):
        return False
    return clabe_check_digit(clabe[:17]) == int(clabe[17])


def panama_mobile(number: str) -> str:
    """Normalize a Panamanian mobile number to E.164 (+507 and eight digits
    starting with 6), the alias used by mobile-number transfers."""
    digits = re.sub(r"[\s().-]", "", number)
    if digits.startswith("+507"):
        digits = digits[4:]
    elif digits.startswith("00507"):
        digits = digits[5:]
    if not (digits.isascii() and digits.isdigit()) or len(digits) != 8 or digits[0] != "6":
        raise ValueError("not a Panamanian mobile number")
    return f"+507{digits}"


class PayeeMatch(StrEnum):
    MATCH = "match"
    CLOSE_MATCH = "close_match"  # show the registered name and let the payer decide
    NO_MATCH = "no_match"  # warn that the money may go to someone else


def _normalize_name(name: str) -> list[str]:
    decomposed = unicodedata.normalize("NFKD", name)
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    words = re.sub(r"[^\w\s]", " ", plain.casefold()).split()
    return words


def check_payee(entered: str, registered: str, close_ratio: float = 0.85) -> PayeeMatch:
    """Compare the name the payer typed with the account holder's name.

    Accents, case, punctuation, extra spaces, and word order do not matter;
    small typing differences are a close match. Anything else is no match.
    """
    typed, actual = _normalize_name(entered), _normalize_name(registered)
    if not typed or not actual:
        return PayeeMatch.NO_MATCH
    if typed == actual:
        return PayeeMatch.MATCH
    if sorted(typed) == sorted(actual):
        return PayeeMatch.CLOSE_MATCH
    ratio = difflib.SequenceMatcher(None, " ".join(typed), " ".join(actual)).ratio()
    return PayeeMatch.CLOSE_MATCH if ratio >= close_ratio else PayeeMatch.NO_MATCH
