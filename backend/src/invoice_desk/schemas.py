"""Data shared by the extractors, the checks and the API."""

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class TaxLine(BaseModel):
    """One VAT rate of the invoice."""

    model_config = ConfigDict(extra="forbid")

    rate: Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]
    base: Money
    amount: Money


class InvoiceData(BaseModel):
    """What we want to know about an invoice. A field that wasn't found is None."""

    model_config = ConfigDict(extra="forbid")

    supplier_name: Text | None = None
    supplier_tax_id: Text | None = None
    customer_tax_id: Text | None = None
    invoice_number: Text | None = None
    issue_date: date | None = None
    due_date: date | None = None
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] = "EUR"
    tax_lines: Annotated[list[TaxLine], Field(max_length=20)] = []
    withholding: Money = Decimal("0.00")
    """Income tax (IRPF) that the customer keeps back, as a positive amount."""
    total: Money | None = None


class Severity(StrEnum):
    ERROR = "error"
    """The invoice can't be approved until it's fixed."""
    WARNING = "warning"
    """Unusual, but a person may accept it."""


class Issue(BaseModel):
    code: str
    field: str
    severity: Severity
    message: str
