"""Read amounts and dates the way they are written on real invoices."""

import re
from datetime import date
from decimal import Decimal

_MONTHS = {
    name: number
    for number, names in enumerate(
        [
            ("enero", "january", "jan", "ene"),
            ("febrero", "february", "feb"),
            ("marzo", "march", "mar"),
            ("abril", "april", "abr", "apr"),
            ("mayo", "may"),
            ("junio", "june", "jun"),
            ("julio", "july", "jul"),
            ("agosto", "august", "ago", "aug"),
            ("septiembre", "setiembre", "september", "sep", "sept"),
            ("octubre", "october", "oct"),
            ("noviembre", "november", "nov"),
            ("diciembre", "december", "dic", "dec"),
        ],
        start=1,
    )
    for name in names
}

_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_DAY_FIRST = re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})\b")
_DAY_MONTH_NAME = re.compile(r"\b(\d{1,2})\s+(?:de\s+)?([a-z]+)\.?,?\s+(?:de\s+|del\s+)?(\d{4})\b")
_MONTH_NAME_DAY = re.compile(r"\b([a-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})\b")


def parse_amount(text: str) -> Decimal | None:
    """Parse "1.234,56 €", "1,234.56" or "(45,00)" into a Decimal.

    The last separator decides the format. A single separator followed by exactly three digits is
    read as a thousands separator, because invoices print two decimals.
    """
    cleaned = re.sub(r"[^\d.,()\-−]", "", text).replace("−", "-")
    digits = re.sub(r"[^\d.,]", "", cleaned).strip(".,")
    if not re.search(r"\d", digits):
        return None
    negative = "-" in cleaned or (cleaned.startswith("(") and cleaned.endswith(")"))

    last = max(digits.rfind(","), digits.rfind("."))
    if last == -1:
        whole, decimals = digits, ""
    else:
        separator = digits[last]
        is_thousands = digits.count(separator) > 1 or (
            len(digits) - last - 1 == 3 and not re.search(r"[.,]", digits[:last])
        )
        whole, decimals = (digits, "") if is_thousands else (digits[:last], digits[last + 1 :])

    whole = re.sub(r"[.,]", "", whole) or "0"
    value = Decimal(f"{whole}.{decimals or '0'}")
    value = value if decimals else value.quantize(Decimal("1"))
    return -value if negative else value


def parse_date(text: str) -> date | None:
    """Return the first valid date in the text.

    Numeric dates are read day first (05/03/2026 is 5 March), as in Spain and most of Europe.
    """
    lowered = text.lower()
    candidates: list[tuple[int, int, int, int]] = []
    for match in _ISO.finditer(lowered):
        year, month, day = (int(part) for part in match.groups())
        candidates.append((match.start(), year, month, day))
    for match in _DAY_FIRST.finditer(lowered):
        day, month, year = (int(part) for part in match.groups())
        candidates.append((match.start(), year + 2000 if year < 100 else year, month, day))
    for match in _DAY_MONTH_NAME.finditer(lowered):
        if month_number := _MONTHS.get(match[2]):
            candidates.append((match.start(), int(match[3]), month_number, int(match[1])))
    for match in _MONTH_NAME_DAY.finditer(lowered):
        if month_number := _MONTHS.get(match[1]):
            candidates.append((match.start(), int(match[3]), month_number, int(match[2])))

    for _, year, month, day in sorted(candidates):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return None
