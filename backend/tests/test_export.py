import csv
from io import BytesIO, StringIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from test_api import upload


def approve(client: TestClient, sample: str, **changes: str) -> None:
    invoice = upload(client, sample)
    url = f"/api/invoices/{invoice['id']}"
    client.put(url, json=invoice["data"] | changes)
    assert client.post(f"{url}/approve").status_code == 200


def test_csv_only_has_approved_invoices_and_can_be_added_up(client: TestClient) -> None:
    approve(client, "wholesaler")
    upload(client, "shop")
    response = client.get("/api/invoices/export", params={"format": "csv"})
    rows = list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))
    assert [(row["VAT %"], row["Base"], row["VAT"], row["Total"]) for row in rows] == [
        ("4.00", "284.40", "11.38", "442.19"),
        ("21.00", "121.00", "25.41", ""),
    ]


def test_formulas_from_a_pdf_are_exported_as_text(client: TestClient) -> None:
    formula = '=HYPERLINK("https://example.com")'
    approve(client, "shop", supplier_name=formula)

    content = client.get("/api/invoices/export", params={"format": "csv"}).content
    [row] = csv.DictReader(StringIO(content.decode("utf-8-sig")))
    assert row["Supplier"] == f"'{formula}"

    workbook = load_workbook(BytesIO(client.get("/api/invoices/export").content))
    cell = workbook["Invoices"]["C2"]
    assert (cell.value, cell.data_type) == (formula, "s")


def test_xlsx_has_real_numbers_and_dates(client: TestClient) -> None:
    approve(client, "shop")
    sheet = load_workbook(BytesIO(client.get("/api/invoices/export").content))["Invoices"]
    assert sheet["A2"].is_date
    assert sheet["L2"].value == 281.33


def test_date_range_includes_both_ends(client: TestClient) -> None:
    approve(client, "shop")  # issued on 2026-03-05

    def count(start: str, end: str) -> int:
        params = {"format": "csv", "start": start, "end": end}
        return len(client.get("/api/invoices/export", params=params).text.splitlines()) - 1

    assert count("2026-03-05", "2026-03-05") == 1
    assert count("2026-03-06", "2026-03-31") == 0
