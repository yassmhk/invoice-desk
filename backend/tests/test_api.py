from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import SAMPLES


def upload(client: TestClient, sample: str, extra: bytes = b"") -> dict[str, Any]:
    """Upload a sample. Extra bytes after the end make it a different file with the same text."""
    content = (SAMPLES / f"{sample}.pdf").read_bytes() + extra
    response = client.post("/api/invoices", files={"file": (f"{sample}.pdf", content)})
    assert response.status_code == 201, response.text
    invoice: dict[str, Any] = response.json()
    return invoice


def codes(invoice: dict[str, Any]) -> list[str]:
    return [issue["code"] for issue in invoice["issues"]]


@pytest.mark.parametrize("headers", [{"X-API-Key": ""}, {"X-API-Key": "wrong"}])
def test_api_key_is_required(client: TestClient, headers: dict[str, str]) -> None:
    assert client.get("/api/invoices", headers=headers).status_code == 401


def test_health_is_public(client: TestClient) -> None:
    assert client.get("/health", headers={"X-API-Key": ""}).json() == {"status": "ok"}


def test_upload_review_and_approve(client: TestClient) -> None:
    invoice = upload(client, "miscalculated")
    url = f"/api/invoices/{invoice['id']}"
    assert codes(invoice) == ["total_mismatch"]
    assert client.post(f"{url}/approve").status_code == 409

    corrected = client.put(url, json=invoice["data"] | {"total": "605.00"}).json()
    assert corrected["issues"] == []
    assert corrected["corrected_fields"] == ["total"]

    approved = client.post(f"{url}/approve").json()
    assert approved["status"] == "approved"
    assert approved["approved_at"]
    # An approved invoice can't change any more.
    assert client.put(url, json=invoice["data"]).status_code == 409
    assert client.post(f"{url}/reject").status_code == 409


def test_edit_tax_lines(client: TestClient) -> None:
    invoice = upload(client, "wholesaler")
    url = f"/api/invoices/{invoice['id']}"
    one = [{"rate": "10.00", "base": "100.00", "amount": "10.00"}]
    three = [*one, *invoice["data"]["tax_lines"]]
    for lines in (one, three, []):
        client.put(url, json=invoice["data"] | {"tax_lines": lines})
        saved = client.get(url).json()["data"]["tax_lines"]
        assert [line["base"] for line in saved] == [line["base"] for line in lines]


def test_same_file_twice(client: TestClient) -> None:
    first = upload(client, "shop")
    content = (SAMPLES / "shop.pdf").read_bytes()
    response = client.post("/api/invoices", files={"file": ("copy.pdf", content)})
    assert response.status_code == 409
    assert response.json()["invoice_id"] == first["id"]


def test_same_invoice_in_another_file(client: TestClient) -> None:
    first = upload(client, "shop")
    second = upload(client, "shop", extra=b"\n")
    assert codes(second) == ["duplicate"]

    client.post(f"/api/invoices/{second['id']}/reject")
    assert codes(client.get(f"/api/invoices/{first['id']}").json()) == []
    # Reopening the copy brings the problem back.
    assert codes(client.post(f"/api/invoices/{second['id']}/reopen").json()) == ["duplicate"]


def test_two_copies_approved_at_once(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    ids = [upload(client, "shop", extra=b"\n" * n)["id"] for n in range(4)]
    # Turn off the friendly check, as if every request had read the table before the others wrote.
    monkeypatch.setattr("invoice_desk.service._duplicates", lambda *_: set())
    with ThreadPoolExecutor(4) as pool:
        responses = pool.map(lambda id_: client.post(f"/api/invoices/{id_}/approve"), ids)
    assert sorted(response.status_code for response in responses) == [200, 409, 409, 409]


def test_rejects_files_that_are_not_readable_pdfs(client: TestClient) -> None:
    def status(content: bytes) -> int:
        files = {"file": ("invoice.pdf", content, "application/pdf")}
        return client.post("/api/invoices", files=files).status_code

    assert status(b"<html>") == 415
    assert status(b"%PDF-1.7 damaged") == 422
    assert status(b"%PDF-" + b"0" * 10 * 1024 * 1024) == 413


def test_list_filters_and_search(client: TestClient) -> None:
    shop, _ = upload(client, "shop"), upload(client, "freelancer")
    client.post(f"/api/invoices/{shop['id']}/approve")

    def names(**params: str) -> list[str]:
        items = client.get("/api/invoices", params=params).json()["items"]
        return [item["data"]["supplier_name"] for item in items]

    assert names() == ["Lucía Ejemplo Prueba", "Papelería La Grapa Azul SL"]
    assert names(status="approved") == ["Papelería La Grapa Azul SL"]
    assert names(search="grapa") == ["Papelería La Grapa Azul SL"]
    assert names(search="F-26") == ["Lucía Ejemplo Prueba"]
    assert names(search="%") == []


def test_download_pdf(client: TestClient) -> None:
    invoice = upload(client, "shop")
    response = client.get(f"/api/invoices/{invoice['id']}/pdf")
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == (SAMPLES / "shop.pdf").read_bytes()


@pytest.mark.parametrize("path", ["", "/pdf"])
def test_unknown_invoice(client: TestClient, path: str) -> None:
    url = f"/api/invoices/00000000-0000-0000-0000-000000000000{path}"
    assert client.get(url).status_code == 404


def test_invalid_data_is_rejected(client: TestClient) -> None:
    invoice = upload(client, "shop")
    url = f"/api/invoices/{invoice['id']}"
    for change in ({"total": "1.234"}, {"supplier_name": "a\x00b"}, {"currency": "euro"}):
        assert client.put(url, json=invoice["data"] | change).status_code == 422
