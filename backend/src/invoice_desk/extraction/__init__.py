"""Get invoice data out of a PDF.

Every extractor returns whatever it found and leaves the rest empty. None of them corrects a
figure: if the numbers don't add up, `invoice_desk.checks` reports it and a person decides.
"""

from typing import Protocol

from invoice_desk.extraction.layout import UnreadablePdfError, read_rows
from invoice_desk.extraction.rules import extract_from_rows
from invoice_desk.schemas import InvoiceData

__all__ = ["Extractor", "RulesExtractor", "UnreadablePdfError"]


class Extractor(Protocol):
    name: str

    def extract(self, pdf: bytes) -> InvoiceData:
        """Read one PDF. Raises UnreadablePdfError if the file can't be opened."""


class RulesExtractor:
    """Local extraction with OCR for scans. Free, repeatable, and no data leaves the server."""

    name = "rules"

    def extract(self, pdf: bytes) -> InvoiceData:
        return extract_from_rows(read_rows(pdf))
