"""Turn a PDF into rows of cells, using the position of each word.

Plain text extraction glues columns together: "Seller Ltd   Bill to Buyer Ltd" becomes one
sentence. Here a wide gap between two words starts a new cell, so columns stay apart.
"""

from dataclasses import dataclass
from io import BytesIO

import pdfplumber
import pypdfium2
import pytesseract

MAX_PAGES = 20
OCR_DPI = 300
OCR_LANGUAGES = "spa+eng"
OCR_TIMEOUT_SECONDS = 30
OCR_MIN_CONFIDENCE = 30

type Rows = list[list[str]]


class UnreadablePdfError(Exception):
    """The file is damaged, protected with a password, or too long."""


@dataclass(frozen=True)
class Word:
    text: str
    left: float
    right: float
    top: float
    bottom: float

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def middle(self) -> float:
        return (self.top + self.bottom) / 2


def read_rows(pdf: bytes) -> Rows:
    """Read every page. A page without text is treated as a scan and goes through OCR."""
    try:
        with pdfplumber.open(BytesIO(pdf)) as document:
            if len(document.pages) > MAX_PAGES:
                raise UnreadablePdfError(f"The PDF has more than {MAX_PAGES} pages.")
            pages = [
                [
                    Word(word["text"], word["x0"], word["x1"], word["top"], word["bottom"])
                    for word in page.extract_words()
                ]
                for page in document.pages
            ]
    except UnreadablePdfError:
        raise
    except Exception as error:  # pdfminer raises many unrelated types on damaged files
        raise UnreadablePdfError("The PDF is damaged or protected with a password.") from error

    rows: Rows = []
    for number, words in enumerate(pages):
        rows += group_words(words or _ocr_page(pdf, number))
    return rows


def group_words(words: list[Word]) -> Rows:
    """Group words into rows, and each row into cells."""
    lines: list[list[Word]] = []
    # Going left to right and comparing with the last word of each line, not with the first,
    # follows the slope of a page that was scanned slightly crooked.
    for word in sorted(words, key=lambda word: word.left):
        candidates = [
            line for line in lines if abs(line[-1].middle - word.middle) < word.height * 0.5
        ]
        if candidates:
            min(candidates, key=lambda line: abs(line[-1].middle - word.middle)).append(word)
        else:
            lines.append([word])

    lines.sort(key=lambda line: line[0].middle)
    return [_split_cells(line) for line in lines]


def _split_cells(line: list[Word]) -> list[str]:
    cells = [[line[0].text]]
    for previous, word in zip(line, line[1:], strict=False):
        if word.left - previous.right > 1.5 * word.height:
            cells.append([])
        cells[-1].append(word.text)
    return [" ".join(cell) for cell in cells]


def _ocr_page(pdf: bytes, number: int) -> list[Word]:
    document = pypdfium2.PdfDocument(pdf)
    try:
        image = document[number].render(scale=OCR_DPI / 72).to_pil().convert("L")
    finally:
        document.close()
    data = pytesseract.image_to_data(
        image,
        lang=OCR_LANGUAGES,
        # Mode 11 looks for text anywhere, which suits forms better than reading paragraphs.
        config="--psm 11",
        timeout=OCR_TIMEOUT_SECONDS,
        output_type=pytesseract.Output.DICT,
    )
    boxes = zip(
        data["text"],
        data["conf"],
        data["left"],
        data["top"],
        data["width"],
        data["height"],
        strict=True,
    )
    return [
        Word(text, left, left + width, top, top + height)
        for text, confidence, left, top, width, height in boxes
        if text.strip() and float(confidence) >= OCR_MIN_CONFIDENCE
    ]
