"""Read the sample PDFs from start to finish, OCR included."""

import json
from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from invoice_desk.checks import find_issues
from invoice_desk.extraction import RulesExtractor, UnreadablePdfError
from invoice_desk.extraction.layout import MAX_PAGES
from invoice_desk.schemas import InvoiceData

SAMPLES = sorted((Path(__file__).parent.parent / "samples" / "pdf").glob("*.pdf"))


@pytest.mark.parametrize("pdf", SAMPLES, ids=lambda path: path.stem)
def test_sample(pdf: Path) -> None:
    expected = InvoiceData.model_validate(json.loads(pdf.with_suffix(".json").read_text("utf-8")))
    data = RulesExtractor().extract(pdf.read_bytes())
    assert data == expected

    codes = [issue.code for issue in find_issues(data, today=date(2026, 4, 1))]
    assert codes == (["total_mismatch"] if pdf.stem == "miscalculated" else [])


def test_damaged_pdf() -> None:
    with pytest.raises(UnreadablePdfError):
        RulesExtractor().extract(b"%PDF-1.7 not really a PDF")


def test_too_many_pages() -> None:
    buffer = BytesIO()
    canvas = Canvas(buffer)
    for _ in range(MAX_PAGES + 1):
        canvas.showPage()
    canvas.save()
    with pytest.raises(UnreadablePdfError, match="pages"):
        RulesExtractor().extract(buffer.getvalue())
