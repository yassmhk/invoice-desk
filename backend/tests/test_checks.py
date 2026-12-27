from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from invoice_desk.checks import find_issues
from invoice_desk.schemas import InvoiceData, Severity

TODAY = date(2026, 3, 10)


def invoice(**changes: Any) -> InvoiceData:
    return InvoiceData.model_validate(
        {
            "supplier_name": "Papelería Ficticia SL",
            "supplier_tax_id": "B12345674",
            "customer_tax_id": "12345678Z",
            "invoice_number": "2026-014",
            "issue_date": "2026-03-05",
            "due_date": "2026-04-04",
            "tax_lines": [{"rate": "21", "base": "100.00", "amount": "21.00"}],
            "total": "121.00",
            **changes,
        }
    )


def found(data: InvoiceData) -> list[tuple[str, str]]:
    return [(issue.code, issue.field) for issue in find_issues(data, TODAY)]


def test_consistent_invoice_has_no_issues() -> None:
    assert found(invoice()) == []


def test_empty_invoice_lists_every_required_field() -> None:
    issues = find_issues(InvoiceData(), TODAY)
    assert {issue.field for issue in issues} == {
        "supplier_name",
        "supplier_tax_id",
        "invoice_number",
        "issue_date",
        "total",
        "tax_lines",
    }
    assert {issue.severity for issue in issues} == {Severity.ERROR}


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"supplier_tax_id": "B12345678"}, ("tax_id_invalid", "supplier_tax_id")),
        ({"customer_tax_id": "FR12345678901"}, ("tax_id_unchecked", "customer_tax_id")),
        ({"issue_date": "2026-03-12"}, ("date_in_future", "issue_date")),
        ({"due_date": "2026-03-04"}, ("due_before_issue", "due_date")),
        ({"total": "112.00"}, ("total_mismatch", "total")),
    ],
)
def test_single_problem(changes: dict[str, str], expected: tuple[str, str]) -> None:
    assert found(invoice(**changes)) == [expected]


def test_several_vat_rates_and_withholding() -> None:
    data = invoice(
        tax_lines=[
            {"rate": "21", "base": "100.00", "amount": "21.00"},
            {"rate": "10", "base": "50.00", "amount": "5.00"},
        ],
        withholding="15.00",
        total="161.00",
    )
    assert found(data) == []


@pytest.mark.parametrize(("amount", "ok"), [("7.02", True), ("7.04", False)])
def test_vat_rounding_tolerance(amount: str, ok: bool) -> None:
    line = {"rate": "21", "base": "33.33", "amount": amount}
    data = invoice(tax_lines=[line], total=str(Decimal("33.33") + Decimal(amount)))
    assert (found(data) == []) is ok


def test_unusual_rate_is_only_a_warning() -> None:
    data = invoice(tax_lines=[{"rate": "20", "base": "100", "amount": "20"}], total="120")
    issues = find_issues(data, TODAY)
    assert [(issue.code, issue.severity) for issue in issues] == [
        ("vat_rate_unusual", Severity.WARNING)
    ]


def test_credit_note_with_negative_amounts() -> None:
    data = invoice(tax_lines=[{"rate": "21", "base": "-100", "amount": "-21"}], total="-121")
    assert found(data) == []
