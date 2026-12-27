"""Layouts that differ from the sample PDFs, written as the rows that `read_rows` returns."""

from datetime import date
from decimal import Decimal

import pytest

from invoice_desk.extraction.rules import extract_from_rows
from invoice_desk.schemas import TaxLine


def tax_line(rate: str, base: str, amount: str) -> TaxLine:
    return TaxLine(rate=Decimal(rate), base=Decimal(base), amount=Decimal(amount))


def test_values_printed_under_their_headers() -> None:
    data = extract_from_rows(
        [
            ["Nº factura", "Fecha", "Vencimiento"],
            ["A-1009", "02/01/2026", "01/02/2026"],
            ["Base imponible", "% IVA", "Cuota", "Total"],
            ["100,00", "21%", "21,00", "121,00"],
        ]
    )
    assert data.invoice_number == "A-1009"
    assert data.issue_date == date(2026, 1, 2)
    assert data.due_date == date(2026, 2, 1)
    assert data.tax_lines == [tax_line("21", "100.00", "21.00")]
    assert data.total == Decimal("121.00")


def test_supplier_printed_next_to_the_customer() -> None:
    data = extract_from_rows(
        [["Emisor", "Cliente"], ["Uno Ficticio SL", "Dos Ficticio SL"], ["B12345674", "A00000000"]]
    )
    assert data.supplier_name == "Uno Ficticio SL"
    assert data.supplier_tax_id == "B12345674"
    assert data.customer_tax_id == "A00000000"


def test_invalid_tax_id_is_kept_so_that_the_checks_report_it() -> None:
    assert extract_from_rows([["NIF: B12345678"]]).supplier_tax_id == "B12345678"


def test_foreign_tax_id_needs_a_label() -> None:
    assert extract_from_rows([["VAT ID: FR12345678901"]]).supplier_tax_id == "FR12345678901"
    assert extract_from_rows([["Ref. FR12345678901"]]).supplier_tax_id is None


def test_product_rows_are_not_vat_lines() -> None:
    data = extract_from_rows(
        [["Servicio técnico", "21%", "80,00", "96,80"], ["Base", "80,00"], ["IVA 21%", "16,80"]]
    )
    assert data.tax_lines == [tax_line("21", "80.00", "16.80")]


def test_several_rates_without_their_bases_are_left_for_a_person() -> None:
    data = extract_from_rows([["Base", "150,00"], ["IVA 21%", "21,00"], ["IVA 10%", "5,00"]])
    assert data.tax_lines == []


def test_exempt_invoice() -> None:
    data = extract_from_rows([["Base imponible", "300,00"], ["Exento de IVA, art. 20"]])
    assert data.tax_lines == [tax_line("0", "300.00", "0.00")]


def test_total_ignores_partial_totals() -> None:
    data = extract_from_rows(
        [["Total base", "100,00"], ["Total IVA", "21,00"], ["Total a pagar", "121,00"]]
    )
    assert data.total == Decimal("121.00")


@pytest.mark.parametrize(
    ("row", "currency"),
    [("Total 10.00 USD", "USD"), ("Total £10.00", "GBP"), ("Total 10,00 €", "EUR")],
)
def test_currency(row: str, currency: str) -> None:
    assert extract_from_rows([[row]]).currency == currency


def test_unrelated_text_gives_an_empty_invoice() -> None:
    data = extract_from_rows([["Hola,"], ["nos vemos el lunes a las 10:30"]])
    assert data.total is None
    assert data.invoice_number is None
    assert data.tax_lines == []


def test_absurd_values_are_dropped_and_the_rest_is_kept() -> None:
    data = extract_from_rows(
        [["Factura 7"], ["X" * 300], ["NIF: B12345674"], ["Total", "99999999999999,00"]]
    )
    assert data.supplier_name is None
    assert data.total is None
    assert data.invoice_number == "7"
    assert data.supplier_tax_id == "B12345674"


def test_credit_note_number_is_not_the_invoice_it_corrects() -> None:
    data = extract_from_rows(
        [["FACTURA RECTIFICATIVA Nº R-12"], ["Rectifica la factura A-55 de 02/01/2026"]]
    )
    assert data.invoice_number == "R-12"

    # Without a number of its own, an empty field is better than the wrong number.
    data = extract_from_rows([["Factura rectificativa"], ["Rectifica la factura A-55"]])
    assert data.invoice_number is None


def test_vat_row_that_explains_its_base() -> None:
    data = extract_from_rows(
        [["Base imponible 21 %", "60,00 €"], ["IVA 21 % sobre 60,00 €", "12,60 €"]]
    )
    assert data.tax_lines == [tax_line("21", "60.00", "12.60")]


def test_title_in_english_is_not_the_supplier() -> None:
    assert extract_from_rows([["Tax invoice"], ["Nowhere Ltd"]]).supplier_name == "Nowhere Ltd"


def test_account_holder_is_the_customer() -> None:
    data = extract_from_rows([["Luz Ficticia SA"], ["Titular: Ana Prueba", "NIF 12345678Z"]])
    assert data.supplier_tax_id is None
    assert data.customer_tax_id == "12345678Z"
