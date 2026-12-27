"""Data shared by the extractors, the checks and the API."""

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
# PDFs can hide control characters in their text, and PostgreSQL rejects some of them.
Text = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00-\x1f\x7f]+$"
    ),
]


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

    @classmethod
    def from_extraction(cls, values: dict[str, Any]) -> Self:
        """Build the data without the fields that aren't valid, so that a person fills them in.

        One absurd value read from a PDF shouldn't make us lose the others.
        """
        try:
            return cls.model_validate(values)
        except ValidationError as error:
            wrong = {str(problem["loc"][0]) for problem in error.errors()}
            return cls.model_validate({k: v for k, v in values.items() if k not in wrong})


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
