"""Rules that decide whether the extracted data makes sense.

They run on every extraction and again on every manual edit, so an invoice is judged the same way
no matter who filled it in.
"""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from invoice_desk.schemas import InvoiceData, Issue, Severity
from invoice_desk.tax_id import is_valid_spanish_tax_id, looks_spanish, normalize_tax_id

# Suppliers round each product line or the whole invoice, so a cent or two of drift is normal.
TOLERANCE = Decimal("0.02")

# General, reduced and super-reduced VAT in Spain, plus exempt.
SPANISH_VAT_RATES = {Decimal(0), Decimal(4), Decimal(10), Decimal(21)}

_REQUIRED = {
    "supplier_name": "Supplier name",
    "supplier_tax_id": "Supplier tax ID",
    "invoice_number": "Invoice number",
    "issue_date": "Issue date",
    "total": "Total",
}


def find_issues(data: InvoiceData, today: date) -> list[Issue]:
    """Return every problem found. An empty list means that the data is consistent."""
    return [
        *_missing_fields(data),
        *_tax_ids(data),
        *_dates(data, today),
        *_tax_lines(data),
        *_total(data),
    ]


def _error(code: str, field: str, message: str) -> Issue:
    return Issue(code=code, field=field, severity=Severity.ERROR, message=message)


def _warning(code: str, field: str, message: str) -> Issue:
    return Issue(code=code, field=field, severity=Severity.WARNING, message=message)


def _missing_fields(data: InvoiceData) -> list[Issue]:
    issues = [
        _error("missing", field, f"{label} is missing.")
        for field, label in _REQUIRED.items()
        if getattr(data, field) is None
    ]
    if not data.tax_lines:
        issues.append(_error("missing", "tax_lines", "Add at least one VAT line, even at 0%."))
    return issues


def _tax_ids(data: InvoiceData) -> list[Issue]:
    issues = []
    for field in ("supplier_tax_id", "customer_tax_id"):
        value = getattr(data, field)
        if value is None:
            continue
        tax_id = normalize_tax_id(value)
        if not looks_spanish(tax_id):
            issues.append(
                _warning("tax_id_unchecked", field, f"{value} isn't a Spanish tax ID: not checked.")
            )
        elif not is_valid_spanish_tax_id(tax_id):
            issues.append(
                _error("tax_id_invalid", field, f"{value} has a wrong control character.")
            )
    return issues


def _dates(data: InvoiceData, today: date) -> list[Issue]:
    if data.issue_date is None:
        return []
    issues = []
    # One day of margin: the server and the supplier may be in different time zones.
    if data.issue_date > today + timedelta(days=1):
        issues.append(_error("date_in_future", "issue_date", "The issue date is in the future."))
    if data.due_date and data.due_date < data.issue_date:
        issues.append(
            _error("due_before_issue", "due_date", "The due date is before the issue date.")
        )
    return issues


def _tax_lines(data: InvoiceData) -> list[Issue]:
    issues = []
    for line in data.tax_lines:
        expected = (line.base * line.rate / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        if abs(expected - line.amount) > TOLERANCE:
            issues.append(
                _error(
                    "vat_mismatch",
                    "tax_lines",
                    f"{line.rate.normalize():f}% of {line.base} is {expected}, not {line.amount}.",
                )
            )
        if line.rate not in SPANISH_VAT_RATES:
            issues.append(
                _warning(
                    "vat_rate_unusual",
                    "tax_lines",
                    f"{line.rate.normalize():f}% isn't a common VAT rate in Spain.",
                )
            )
    return issues


def _total(data: InvoiceData) -> list[Issue]:
    if data.total is None or not data.tax_lines:
        return []
    expected = sum((line.base + line.amount for line in data.tax_lines), -data.withholding)
    if abs(expected - data.total) <= TOLERANCE:
        return []
    return [_error("total_mismatch", "total", f"Bases, VAT and withholding add up to {expected}.")]
