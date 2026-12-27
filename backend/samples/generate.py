"""Create the sample invoices, with the right answers next to each PDF.

    uv run python samples/generate.py

Every company, person and number is made up. The layouts copy habits seen on real invoices:
Spanish and English, one or several VAT rates, income tax withheld, and a scan with no text.
"""

import json
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import Any

import pypdfium2
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

OUTPUT = Path(__file__).parent / "pdf"
WIDTH, HEIGHT = A4
Draw = Callable[[Canvas], None]


def text(canvas: Canvas, x: float, y: float, content: str, size: int = 10, bold: bool = False):
    canvas.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    canvas.drawString(x, HEIGHT - y, content)


def right(canvas: Canvas, x: float, y: float, content: str, size: int = 10, bold: bool = False):
    canvas.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    canvas.drawRightString(x, HEIGHT - y, content)


def rule(canvas: Canvas, y: float) -> None:
    canvas.setLineWidth(0.5)
    canvas.line(50, HEIGHT - y, WIDTH - 50, HEIGHT - y)


def shop(canvas: Canvas) -> None:
    """Spanish shop: supplier on top, summary at the bottom."""
    text(canvas, 50, 60, "Papelería La Grapa Azul SL", 16, bold=True)
    text(canvas, 50, 78, "NIF: B12345674")
    text(canvas, 50, 92, "Calle Inventada 12, 28000 Madrid")
    right(canvas, 545, 60, "FACTURA", 16, bold=True)
    right(canvas, 545, 78, "Factura nº: 2026/0148")
    right(canvas, 545, 92, "Fecha: 05/03/2026")
    right(canvas, 545, 106, "Vencimiento: 04/04/2026")
    text(canvas, 50, 150, "Cliente", bold=True)
    text(canvas, 50, 165, "Estudio Ejemplo SL")
    text(canvas, 50, 180, "NIF: B00000000")
    rule(canvas, 210)
    for y, row in enumerate([("Folios A4, 20 paquetes", "82,60"), ("Tóner negro", "149,90")]):
        text(canvas, 50, 230 + y * 18, row[0])
        right(canvas, 545, 230 + y * 18, row[1])
    rule(canvas, 270)
    for y, (label, amount) in enumerate(
        [("Base imponible", "232,50 €"), ("IVA 21%", "48,83 €"), ("Total factura", "281,33 €")]
    ):
        text(canvas, 380, 295 + y * 18, label)
        right(canvas, 545, 295 + y * 18, amount)


def freelancer(canvas: Canvas) -> None:
    """Spanish freelancer: customer first by eye, dates in words, income tax withheld."""
    text(canvas, 50, 60, "Factura F-26-031", 18, bold=True)
    text(canvas, 50, 80, "3 de febrero de 2026")
    text(canvas, 50, 120, "Emisor", bold=True)
    text(canvas, 320, 120, "Facturar a", bold=True)
    text(canvas, 50, 135, "Lucía Ejemplo Prueba")
    text(canvas, 320, 135, "Talleres Quimera SA")
    text(canvas, 50, 150, "12345678Z")
    text(canvas, 320, 150, "A00000000")
    rule(canvas, 175)
    text(canvas, 50, 195, "Diseño de catálogo, 40 horas a 30,00 €")
    right(canvas, 545, 195, "1.200,00 €")
    rule(canvas, 210)
    for y, (label, amount) in enumerate(
        [
            ("Base imponible", "1.200,00 €"),
            ("IVA (21 %)", "252,00 €"),
            ("Retención IRPF (15 %)", "-180,00 €"),
            ("TOTAL A PAGAR", "1.272,00 €"),
        ]
    ):
        text(canvas, 340, 235 + y * 18, label)
        right(canvas, 545, 235 + y * 18, amount)


def wholesaler(canvas: Canvas) -> None:
    """Food wholesaler: two VAT rates in a table."""
    text(canvas, 50, 60, "Distribuciones Huerta Imaginaria SA", 14, bold=True)
    text(canvas, 50, 76, "CIF A-00000000 · Polígono Sin Nombre, nave 3")
    text(canvas, 50, 110, "Nº factura: HI-004512")
    text(canvas, 250, 110, "Fecha factura: 17-01-2026")
    text(canvas, 420, 110, "Vto.: 16-02-2026")
    text(canvas, 50, 140, "Cliente: Restaurante El Plato Hipotético SL")
    text(canvas, 50, 155, "NIF cliente: B12345674")
    rule(canvas, 175)
    rows = [("Tomate, 60 kg", "4%", "96,00"), ("Aceite, 24 botellas", "4%", "188,40")]
    rows += [("Refrescos, 10 cajas", "21%", "121,00")]
    for y, row in enumerate(rows):
        text(canvas, 50, 195 + y * 16, row[0])
        right(canvas, 545, 195 + y * 16, row[2])
    rule(canvas, 250)
    for x, label in ((200, "Tipo IVA"), (330, "Base"), (440, "Cuota")):
        right(canvas, x, 270, label, bold=True)
    for y, row in enumerate([("4%", "284,40", "11,38"), ("21%", "121,00", "25,41")]):
        for x, value in zip((200, 330, 440), row, strict=True):
            right(canvas, x, 288 + y * 16, value)
    text(canvas, 380, 340, "TOTAL", 12, bold=True)
    right(canvas, 545, 340, "442,19 EUR", 12, bold=True)


def software(canvas: Canvas) -> None:
    """Invoice in English with a decimal point."""
    text(canvas, 50, 60, "INVOICE", 20, bold=True)
    text(canvas, 50, 90, "Nimbus Placeholder SL", bold=True)
    text(canvas, 50, 104, "VAT ID: ESB00000000")
    text(canvas, 50, 118, "Avenida de Mentira 7, Valencia, Spain")
    right(canvas, 545, 90, "Invoice number: NP-2026-0077")
    right(canvas, 545, 104, "Invoice date: March 1, 2026")
    right(canvas, 545, 118, "Due date: March 31, 2026")
    text(canvas, 50, 155, "Bill to", bold=True)
    text(canvas, 50, 170, "Estudio Ejemplo SL")
    text(canvas, 50, 184, "VAT ID: ESB12345674")
    rule(canvas, 200)
    text(canvas, 50, 220, "Team plan, 12 seats")
    right(canvas, 545, 220, "1,440.00")
    rule(canvas, 235)
    for y, (label, amount) in enumerate(
        [("Subtotal", "€1,440.00"), ("VAT 21%", "€302.40"), ("Total due", "€1,742.40")]
    ):
        text(canvas, 380, 260 + y * 18, label)
        right(canvas, 545, 260 + y * 18, amount)


def workshop(canvas: Canvas) -> None:
    """Printed, then scanned: the PDF only holds a picture."""
    text(canvas, 50, 70, "Carpintería Los Tablones SL", 16, bold=True)
    text(canvas, 50, 92, "NIF: B12345674", 12)
    text(canvas, 50, 130, "Factura nº: 87/2026", 12)
    text(canvas, 320, 130, "Fecha: 12/02/2026", 12)
    text(canvas, 50, 165, "Cliente: Hotel Mirador Inexistente SA", 12)
    text(canvas, 50, 183, "NIF: A00000000", 12)
    text(canvas, 50, 230, "Reparación de dos puertas", 12)
    right(canvas, 545, 230, "340,00", 12)
    for y, (label, amount) in enumerate(
        [("Base imponible", "340,00"), ("IVA 21%", "71,40"), ("Total", "411,40")]
    ):
        text(canvas, 330, 280 + y * 22, label, 12)
        right(canvas, 545, 280 + y * 22, amount, 12)


def miscalculated(canvas: Canvas) -> None:
    """The supplier swapped two digits of the total, so the checks must catch it."""
    text(canvas, 50, 60, "Imprenta Tinta Supuesta SL", 16, bold=True)
    text(canvas, 50, 78, "NIF: B00000000")
    text(canvas, 50, 110, "Factura número: T-551")
    text(canvas, 50, 126, "Fecha de emisión: 20/02/2026")
    text(canvas, 50, 160, "Cliente: Estudio Ejemplo SL, NIF B12345674")
    for y, (label, amount) in enumerate(
        [("Base imponible", "500,00 €"), ("IVA 21%", "105,00 €"), ("TOTAL", "650,00 €")]
    ):
        text(canvas, 340, 220 + y * 18, label)
        right(canvas, 545, 220 + y * 18, amount)


def render(draw: Draw, *, scanned: bool = False) -> bytes:
    buffer = BytesIO()
    # invariant: the same input always gives the same bytes, so Git only sees real changes.
    canvas = Canvas(buffer, pagesize=A4, invariant=True)
    draw(canvas)
    canvas.save()
    if not scanned:
        return buffer.getvalue()

    page = pypdfium2.PdfDocument(buffer.getvalue())[0]
    picture = page.render(scale=200 / 72).to_pil().convert("L")
    picture = picture.rotate(0.6, fillcolor=255, resample=3)
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=A4, invariant=True)
    canvas.drawImage(ImageReader(picture), 0, 0, WIDTH, HEIGHT)
    canvas.save()
    return buffer.getvalue()


def answers(
    supplier: tuple[str, str],
    customer_tax_id: str,
    number: str,
    dates: tuple[str, str | None],
    tax_lines: list[tuple[str, str, str]],
    total: str,
    withholding: str = "0.00",
) -> dict[str, Any]:
    return {
        "supplier_name": supplier[0],
        "supplier_tax_id": supplier[1],
        "customer_tax_id": customer_tax_id,
        "invoice_number": number,
        "issue_date": dates[0],
        "due_date": dates[1],
        "currency": "EUR",
        "tax_lines": [{"rate": r, "base": b, "amount": a} for r, b, a in tax_lines],
        "withholding": withholding,
        "total": total,
    }


SAMPLES: dict[str, tuple[Draw, bool, dict[str, Any]]] = {
    "shop": (
        shop,
        False,
        answers(
            ("Papelería La Grapa Azul SL", "B12345674"),
            "B00000000",
            "2026/0148",
            ("2026-03-05", "2026-04-04"),
            [("21", "232.50", "48.83")],
            "281.33",
        ),
    ),
    "freelancer": (
        freelancer,
        False,
        answers(
            ("Lucía Ejemplo Prueba", "12345678Z"),
            "A00000000",
            "F-26-031",
            ("2026-02-03", None),
            [("21", "1200.00", "252.00")],
            "1272.00",
            withholding="180.00",
        ),
    ),
    "wholesaler": (
        wholesaler,
        False,
        answers(
            ("Distribuciones Huerta Imaginaria SA", "A00000000"),
            "B12345674",
            "HI-004512",
            ("2026-01-17", "2026-02-16"),
            [("4", "284.40", "11.38"), ("21", "121.00", "25.41")],
            "442.19",
        ),
    ),
    "software": (
        software,
        False,
        answers(
            ("Nimbus Placeholder SL", "B00000000"),
            "B12345674",
            "NP-2026-0077",
            ("2026-03-01", "2026-03-31"),
            [("21", "1440.00", "302.40")],
            "1742.40",
        ),
    ),
    "workshop-scan": (
        workshop,
        True,
        answers(
            ("Carpintería Los Tablones SL", "B12345674"),
            "A00000000",
            "87/2026",
            ("2026-02-12", None),
            [("21", "340.00", "71.40")],
            "411.40",
        ),
    ),
    "miscalculated": (
        miscalculated,
        False,
        answers(
            ("Imprenta Tinta Supuesta SL", "B00000000"),
            "B12345674",
            "T-551",
            ("2026-02-20", None),
            [("21", "500.00", "105.00")],
            "650.00",
        ),
    ),
}


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    for name, (draw, scanned, expected) in SAMPLES.items():
        (OUTPUT / f"{name}.pdf").write_bytes(render(draw, scanned=scanned))
        content = json.dumps(expected, ensure_ascii=False, indent=2)
        (OUTPUT / f"{name}.json").write_text(content + "\n", encoding="utf-8")
        print(name)


if __name__ == "__main__":
    main()
