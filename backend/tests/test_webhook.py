"""The receiver is a real local HTTP server, so signatures are checked on the bytes received."""

import json
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import API_KEY
from invoice_desk.api import create_app
from invoice_desk.config import Settings
from invoice_desk.webhook import sign
from test_api import upload

SECRET = "webhook-secret"


class Receiver(HTTPServer):
    answer = 200

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.requests: list[tuple[dict[str, str], bytes]] = []


class Handler(BaseHTTPRequestHandler):
    server: Receiver

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.requests.append((dict(self.headers), body))
        self.send_response(self.server.answer)
        self.end_headers()

    def log_message(self, *args: Any) -> None:
        pass


@pytest.fixture
def receiver() -> Iterator[Receiver]:
    server = Receiver()
    Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def client(settings: Settings, receiver: Receiver) -> Iterator[TestClient]:
    webhook = {
        "webhook_url": f"http://127.0.0.1:{receiver.server_port}/invoices",
        "webhook_secret": SECRET,
    }
    settings = Settings.model_validate(settings.model_dump() | webhook)
    with TestClient(create_app(settings), headers={"X-API-Key": API_KEY}) as client:
        yield client


def test_approval_is_sent_and_signed(client: TestClient, receiver: Receiver) -> None:
    invoice = upload(client, "shop")
    client.post(f"/api/invoices/{invoice['id']}/approve")

    [(headers, body)] = receiver.requests
    headers = {name.lower(): value for name, value in headers.items()}
    assert headers["x-signature"] == sign(SECRET, headers["x-timestamp"], body)
    payload = json.loads(body)
    assert payload["event"] == "invoice.approved"
    assert payload["invoice_id"] == invoice["id"]
    assert payload["data"]["total"] == "281.33"

    saved = client.get(f"/api/invoices/{invoice['id']}").json()
    assert saved["webhook_delivered_at"]
    assert saved["webhook_error"] is None


def test_failure_is_shown_and_can_be_sent_again(client: TestClient, receiver: Receiver) -> None:
    receiver.answer = 500
    url = f"/api/invoices/{upload(client, 'shop')['id']}"
    client.post(f"{url}/approve")
    saved = client.get(url).json()
    assert saved["status"] == "approved"
    assert saved["webhook_error"] == "The receiver answered 500."

    receiver.answer = 200
    assert client.post(f"{url}/webhook").json()["webhook_error"] is None
    assert len(receiver.requests) == 2


def test_pending_invoice_is_never_sent(client: TestClient, receiver: Receiver) -> None:
    invoice = upload(client, "shop")
    assert client.post(f"/api/invoices/{invoice['id']}/webhook").status_code == 409
    assert receiver.requests == []
