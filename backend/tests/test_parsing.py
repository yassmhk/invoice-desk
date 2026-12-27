from datetime import date
from decimal import Decimal

import pytest

from invoice_desk.parsing import parse_amount, parse_date


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1.234,56 €", "1234.56"),
        ("$1,234.56", "1234.56"),
        ("1.234.567,80", "1234567.80"),
        ("1.500", "1500"),
        ("12,5", "12.5"),
        ("250", "250"),
        ("-45,00", "-45.00"),
        ("−45,00 €", "-45.00"),
        ("(45.00)", "-45.00"),
        ("0,00", "0.00"),
    ],
)
def test_parse_amount(text: str, expected: str) -> None:
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["", "€", "total", ".,"])
def test_parse_amount_without_digits(text: str) -> None:
    assert parse_amount(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Fecha: 05/03/2026", date(2026, 3, 5)),
        ("05-03-26", date(2026, 3, 5)),
        ("2026-03-05", date(2026, 3, 5)),
        ("5 de marzo de 2026", date(2026, 3, 5)),
        ("5 March 2026", date(2026, 3, 5)),
        ("March 5, 2026", date(2026, 3, 5)),
        ("31/02/2026 01/03/2026", date(2026, 3, 1)),
    ],
)
def test_parse_date(text: str, expected: date) -> None:
    assert parse_date(text) == expected


def test_parse_date_rejects_impossible_dates() -> None:
    assert parse_date("31/02/2026") is None
    assert parse_date("Factura 12/2026") is None
