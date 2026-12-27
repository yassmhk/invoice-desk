"""Export approved invoices as Excel or CSV, with one row per VAT rate."""

import csv
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from invoice_desk.models import Invoice

type Cell = str | Decimal | date | None

HEADERS = [
    "Issue date",
    "Number",
    "Supplier",
    "Supplier tax ID",
    "Customer tax ID",
    "Due date",
    "Currency",
    "VAT %",
    "Base",
    "VAT",
    "Withholding",
    "Total",
]
_WIDTHS = [12, 18, 36, 16, 16, 12, 9, 8, 12, 12, 12, 12]
_MONEY_COLUMNS = {"Base", "VAT", "Withholding", "Total"}


def build_rows(invoices: Sequence[Invoice]) -> list[list[Cell]]:
    rows: list[list[Cell]] = []
    for invoice in invoices:
        for position, line in enumerate(invoice.tax_lines):
            # Whole-invoice amounts go only in the first row, so that columns can be added up.
            is_first = position == 0
            rows.append(
                [
                    invoice.issue_date,
                    invoice.invoice_number,
                    invoice.supplier_name,
                    invoice.supplier_tax_id,
                    invoice.customer_tax_id,
                    invoice.due_date,
                    invoice.currency,
                    line.rate,
                    line.base,
                    line.amount,
                    invoice.withholding if is_first else None,
                    invoice.total if is_first else None,
                ]
            )
    return rows


def to_csv(invoices: Sequence[Invoice]) -> bytes:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADERS)
    for row in build_rows(invoices):
        writer.writerow([_harmless(cell) for cell in row])
    # Excel needs the byte order mark to read accents correctly.
    return buffer.getvalue().encode("utf-8-sig")


def _harmless(cell: Cell) -> Cell:
    """Stop spreadsheets from running text as a formula. Suppliers choose what a PDF says."""
    if isinstance(cell, str) and cell.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{cell}"
    return cell


def to_xlsx(invoices: Sequence[Invoice]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None  # noqa: S101 - a new workbook always has one sheet
    sheet.title = "Invoices"
    sheet.append(HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in build_rows(invoices):
        sheet.append(row)
        for cell, header in zip(sheet[sheet.max_row], HEADERS, strict=True):
            if isinstance(cell.value, str):
                cell.data_type = "s"  # otherwise openpyxl saves "=..." as a formula
            elif header in _MONEY_COLUMNS:
                cell.number_format = "#,##0.00"
    for column, width in enumerate(_WIDTHS, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.freeze_panes = "A2"
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
