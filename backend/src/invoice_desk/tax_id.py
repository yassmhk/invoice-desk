"""Check the control character of Spanish tax IDs (NIF, NIE and company NIF)."""

import re

_PERSON_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"
_COMPANY_LETTERS = "JABCDEFGHI"

_PERSON = re.compile(r"[0-9XYZKLM]\d{7}[A-Z]")
_COMPANY = re.compile(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]")

# Entity types whose control character is always a letter, or always a digit.
_LETTER_ONLY = set("NPQRSW")
_DIGIT_ONLY = set("ABEH")


def normalize_tax_id(text: str) -> str:
    """Remove separators and the ES prefix: "ES B-12.345.674" becomes "B12345674"."""
    compact = re.sub(r"[^A-Z0-9]", "", text.upper())
    without_prefix = compact.removeprefix("ES")
    return without_prefix if looks_spanish(without_prefix) else compact


def looks_spanish(tax_id: str) -> bool:
    """Whether a normalized ID has the shape of a Spanish one, valid or not."""
    return bool(_PERSON.fullmatch(tax_id) or _COMPANY.fullmatch(tax_id))


def is_valid_spanish_tax_id(tax_id: str) -> bool:
    """Check the control character of a normalized ID.

    This finds typing and reading mistakes. It doesn't prove that the ID belongs to anyone.
    """
    if _PERSON.fullmatch(tax_id):
        return tax_id[-1] == _person_control(tax_id)
    if _COMPANY.fullmatch(tax_id):
        return _is_valid_company(tax_id)
    return False


def _person_control(tax_id: str) -> str:
    # NIE: X, Y and Z stand for 0, 1 and 2. K, L and M are left out of the number.
    prefix = {"X": "0", "Y": "1", "Z": "2", "K": "", "L": "", "M": ""}.get(tax_id[0], tax_id[0])
    return _PERSON_LETTERS[int(prefix + tax_id[1:-1]) % 23]


def _is_valid_company(tax_id: str) -> bool:
    digits = [int(char) for char in tax_id[1:-1]]
    doubled = (sum(divmod(digit * 2, 10)) for digit in digits[0::2])
    control = -(sum(doubled) + sum(digits[1::2])) % 10

    kind, last = tax_id[0], tax_id[-1]
    matches_digit = last == str(control) and kind not in _LETTER_ONLY
    matches_letter = last == _COMPANY_LETTERS[control] and kind not in _DIGIT_ONLY
    return matches_digit or matches_letter
