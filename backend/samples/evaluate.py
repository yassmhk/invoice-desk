"""Measure how many fields an extractor gets right on the sample invoices.

uv run python samples/evaluate.py
"""

import json
from pathlib import Path

from invoice_desk.extraction import Extractor, RulesExtractor
from invoice_desk.schemas import InvoiceData

FOLDER = Path(__file__).parent / "pdf"


def evaluate(extractor: Extractor) -> tuple[int, int]:
    right = total = 0
    for pdf in sorted(FOLDER.glob("*.pdf")):
        expected = InvoiceData.model_validate(json.loads(pdf.with_suffix(".json").read_text()))
        found = extractor.extract(pdf.read_bytes())
        wrong = [
            f"{field}: {getattr(found, field)!r} instead of {getattr(expected, field)!r}"
            for field in InvoiceData.model_fields
            if getattr(found, field) != getattr(expected, field)
        ]
        fields = len(InvoiceData.model_fields)
        right, total = right + fields - len(wrong), total + fields
        print(f"{pdf.stem}: {fields - len(wrong)}/{fields}")
        for problem in wrong:
            print(f"  {problem}")
    return right, total


if __name__ == "__main__":
    right, total = evaluate(RulesExtractor())
    print(f"\n{right} of {total} fields right ({right / total:.1%})")
