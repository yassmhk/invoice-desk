"""Find the invoice fields in rows of text with labels and patterns, in Spanish and English."""

import re
from collections.abc import Iterator
from datetime import date
from decimal import Decimal

from invoice_desk.extraction.layout import Rows
from invoice_desk.parsing import parse_amount, parse_date
from invoice_desk.schemas import InvoiceData
from invoice_desk.tax_id import looks_spanish, normalize_tax_id


def _regex(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


_NUMBER_WORD = r"(?:number|n[úu]m(?:ero|\.)?|n\.?\s?[ºo°]\.?|no\.|#)"
_INVOICE_WORD = r"(?:factura(?:\s+(?:rectificativa|simplificada))?|invoice)"
_INVOICE_NUMBER = _regex(
    rf"(?:{_NUMBER_WORD}\s*(?:de\s+)?{_INVOICE_WORD}|\b{_INVOICE_WORD}\s*{_NUMBER_WORD}?)"
    r"\s*:?\s*([A-Z0-9][A-Z0-9/_.\-]*)"
)
# A credit note also prints the number of the invoice that it corrects.
_OTHER_INVOICE = _regex(r"\b(?:rectifica|corrige|anula|corrects|original invoice)\b")
_INVOICE_NUMBER_HEADER = _regex(
    rf"^(?:{_NUMBER_WORD}\s*(?:de\s+)?)?(?:factura|invoice)(?:\s*{_NUMBER_WORD})?$|^{_NUMBER_WORD}$"
)
_MONEY = _regex(r"[-−(]?\s?[€$£]?\s?\d[\d.,]*[.,]\d{2}(?![\d.,]*\d|\s?%)\)?")
_RATE = _regex(r"(\d{1,2}(?:[.,]\d{1,2})?)\s?%")

_CUSTOMER = _regex(
    r"^(?:cliente|destinatario|titular|facturar a|facturado a|bill(?:ed)? to|customer)\b"
)
_NOT_A_NAME = _regex(
    r"^(?:factura|(?:tax )?invoice|emisor|proveedor|supplier|from|fecha|date|due|vencimiento|vto"
    r"|nif|cif|vat|n\.?[ºo°]|n[úu]m|p[áa]gina|page|tel)\b"
)
_SUPPLIER_LABEL = _regex(r"^(?:emisor|proveedor|supplier|from)\s*:\s*")

_TAX_ID = _regex(r"\b(?:ES[- ]?)?(?:[A-Z][- ]?\d{7}[- ]?[0-9A-Z]|\d{8}[- ]?[A-Z])\b")
_FOREIGN_TAX_ID = _regex(
    r"\b(?:nif|cif|vat(?: id| number| no\.?)?)\s*:?\s*([A-Z]{2}[0-9A-Z]{8,12})\b"
)

_DUE = _regex(r"\b(?:vencimiento|vto|vence|due|payable by)\b")
_ISSUED = _regex(r"\b(?:fecha|date|issued)\b")

_VAT = _regex(r"\b(?:iva|i\.v\.a\.?|vat)\b")
_BASE = _regex(r"\b(?:base(?: imponible)?|subtotal|taxable amount|net amount)\b")
_OVER = _regex(r"\b(?:sobre|on|of)\b")
_EXEMPT = _regex(r"\b(?:exent[oa]|exempt)\b")
_WITHHOLDING = _regex(r"\b(?:irpf|retenci[óo]n|withholding)\b")
_TOTAL = _regex(r"^(?:importe\s+)?total\b(?!\s+(?:base|iva|vat|bruto|net))|^amount due\b")


def extract_from_rows(rows: Rows) -> InvoiceData:
    supplier_cells, customer_cells = _split_parties(rows)
    issue_date = _date_near(rows, _ISSUED, exclude=_DUE) or _first_date(rows, exclude=_DUE)
    return InvoiceData.from_extraction(
        {
            "supplier_name": _supplier_name(supplier_cells),
            "supplier_tax_id": _tax_id(supplier_cells),
            "customer_tax_id": _tax_id(customer_cells),
            "invoice_number": _invoice_number(rows),
            "issue_date": issue_date,
            "due_date": _date_near(rows, _DUE),
            "currency": _currency(rows),
            "tax_lines": _tax_lines(rows),
            "withholding": abs(_last_amount(rows, _WITHHOLDING) or Decimal("0.00")),
            "total": _last_amount(rows, _TOTAL),
        }
    )


def _split_parties(rows: Rows) -> tuple[list[str], list[str]]:
    """Separate the cells about the supplier from those about the customer.

    The customer block starts at its label. When the label isn't in the first column, only the
    cells from that column on belong to the customer: the supplier is printed next to it.
    """
    start = next(
        (
            (row_number, column)
            for row_number, row in enumerate(rows)
            for column, cell in enumerate(row)
            if _CUSTOMER.search(cell)
        ),
        None,
    )
    supplier: list[str] = []
    customer: list[str] = []
    for row_number, row in enumerate(rows):
        for column, cell in enumerate(row):
            is_customer = start is not None and row_number >= start[0] and column >= start[1]
            (customer if is_customer else supplier).append(cell)
    return supplier, customer


def _tax_id(cells: list[str]) -> str | None:
    for cell in cells:
        for match in _TAX_ID.finditer(cell):
            tax_id = normalize_tax_id(match[0])
            if looks_spanish(tax_id):
                return tax_id
        if foreign := _FOREIGN_TAX_ID.search(cell):
            return foreign[1].upper()
    return None


def _supplier_name(cells: list[str]) -> str | None:
    """The first text that isn't a label, a date or a number: suppliers print their name on top."""
    for cell in cells:
        if named := _SUPPLIER_LABEL.sub("", cell, count=1).strip():
            if named != cell:
                return named
            is_text = len(re.findall(r"[^\W\d_]", cell)) >= 3
            if is_text and not _NOT_A_NAME.search(cell) and parse_date(cell) is None:
                return cell
    return None


def _invoice_number(rows: Rows) -> str | None:
    # Cells first, so that a value is never taken from the next column by accident. Then whole
    # rows, for layouts that print the label and its value in different columns.
    cells = [cell for row in rows for cell in row]
    for text in cells + [" ".join(row) for row in rows]:
        if _OTHER_INVOICE.search(text):
            continue
        for match in _INVOICE_NUMBER.finditer(text):
            value = match[1].rstrip(".-/")
            if re.search(r"\d", value) and parse_date(value) is None:
                return value
    for row_number, column in _find_cells(rows, _INVOICE_NUMBER_HEADER):
        value = _cell_below(rows, row_number, column)
        if re.fullmatch(r"[\w/.\-]*\d[\w/.\-]*", value) and parse_date(value) is None:
            return value
    return None


def _find_cells(rows: Rows, label: re.Pattern[str]) -> Iterator[tuple[int, int]]:
    for row_number, row in enumerate(rows):
        for column, cell in enumerate(row):
            if label.search(cell):
                yield row_number, column


def _cell_below(rows: Rows, row_number: int, column: int) -> str:
    """The value under a table header. Both rows need the same cells, or columns won't match."""
    if row_number + 1 == len(rows) or len(rows[row_number + 1]) != len(rows[row_number]):
        return ""
    return rows[row_number + 1][column]


def _date_near(
    rows: Rows, label: re.Pattern[str], exclude: re.Pattern[str] | None = None
) -> date | None:
    """The date in the cell with the label, in the next cell of the row, or under the label."""
    for row_number, column in _find_cells(rows, label):
        row = rows[row_number]
        if exclude and exclude.search(row[column]):
            continue
        following = row[column + 1] if column + 1 < len(row) else ""
        for text in (row[column], following, _cell_below(rows, row_number, column)):
            if found := parse_date(text):
                return found
    return None


def _first_date(rows: Rows, exclude: re.Pattern[str]) -> date | None:
    dates = (parse_date(cell) for row in rows for cell in row if not exclude.search(cell))
    return next((found for found in dates if found), None)


def _amounts(text: str) -> list[Decimal]:
    parsed = (parse_amount(match[0]) for match in _MONEY.finditer(text))
    return [amount for amount in parsed if amount is not None]


def _labelled_amounts(rows: Rows, label: re.Pattern[str]) -> Iterator[Decimal]:
    for row_number, column in _find_cells(rows, label):
        beside = _amounts(" ".join(rows[row_number][column:]))
        if amounts := beside or _amounts(_cell_below(rows, row_number, column)):
            yield amounts[-1]


def _last_amount(rows: Rows, label: re.Pattern[str]) -> Decimal | None:
    """The amount of the last row with the label: summaries come after partial totals."""
    return next(reversed(list(_labelled_amounts(rows, label))), None)


def _tax_lines(rows: Rows) -> list[dict[str, Decimal]]:
    base = _last_amount(rows, _BASE)
    complete: list[dict[str, Decimal]] = []
    without_base: list[tuple[Decimal, Decimal]] = []
    for row in rows:
        text = " ".join(row)
        rate_match = _RATE.search(text)
        if rate_match is None or _WITHHOLDING.search(text):
            continue
        rate = Decimal(rate_match[1].replace(",", "."))
        amounts = _amounts(text)
        # A third amount is the total of the row.
        if len(amounts) in (2, 3) and _is_tax_row(text):
            complete.append(_tax_line(rate, amounts[0], amounts[1]))
        elif len(amounts) == 1 and _VAT.search(text):
            without_base.append((rate, amounts[0]))

    if complete:
        return complete
    # With several rates and one base we can't tell which part belongs to each: leave it empty.
    if base is not None and len(without_base) == 1:
        rate, amount = without_base[0]
        return [{"rate": rate, "base": base, "amount": amount}]
    if base is not None and not without_base and any(_EXEMPT.search(" ".join(r)) for r in rows):
        return [{"rate": Decimal(0), "base": base, "amount": Decimal("0.00")}]
    return []


def _is_tax_row(text: str) -> bool:
    """Whether a row with a rate and two amounts is about VAT, and not a product."""
    rest = text
    for expected in (_RATE, _MONEY, _VAT, _BASE, _OVER):
        rest = expected.sub("", rest)
    return not re.search(r"[^\W\d_]{4,}", rest)


def _tax_line(rate: Decimal, first: Decimal, second: Decimal) -> dict[str, Decimal]:
    # Some tables print the base first and others the VAT. VAT never exceeds its base.
    base, amount = (first, second) if abs(first) >= abs(second) else (second, first)
    return {"rate": rate, "base": base, "amount": amount}


def _currency(rows: Rows) -> str:
    text = " ".join(cell for row in rows for cell in row)
    if "€" in text or re.search(r"\bEUR\b", text):
        return "EUR"
    for code, symbol in (("USD", r"\$"), ("GBP", "£")):
        if re.search(rf"{symbol}|\b{code}\b", text):
            return code
    return "EUR"
