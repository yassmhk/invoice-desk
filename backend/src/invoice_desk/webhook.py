"""Tell another system, such as n8n, that an invoice was approved."""

import hashlib
import hmac
import json
import time
import uuid
from datetime import UTC, datetime

import httpx2
from sqlalchemy.orm import Session, sessionmaker

from invoice_desk import service
from invoice_desk.config import Settings
from invoice_desk.models import Invoice

TIMEOUT_SECONDS = 10


def sign(secret: str, timestamp: str, body: bytes) -> str:
    """Sign the time together with the body, so that an old request can't be sent again later."""
    message = timestamp.encode() + b"." + body
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def deliver(settings: Settings, sessions: sessionmaker[Session], invoice_id: uuid.UUID) -> None:
    """Send one approved invoice and save the outcome.

    There is a single attempt. If it fails, the error is shown with the invoice and a person can
    send it again. The invoice ID lets the receiver ignore repeated deliveries.
    """
    if settings.webhook_url is None:
        return
    with sessions() as session:
        invoice = service.get_invoice(session, invoice_id)
        error = _post(settings, invoice)
        invoice.webhook_error = error
        if error is None:
            invoice.webhook_delivered_at = datetime.now(UTC)
        session.commit()


def _post(settings: Settings, invoice: Invoice) -> str | None:
    body = json.dumps(
        {
            "event": "invoice.approved",
            "invoice_id": str(invoice.id),
            "approved_at": invoice.approved_at.isoformat() if invoice.approved_at else None,
            "data": service.read_data(invoice).model_dump(mode="json"),
        }
    ).encode()
    headers = {"Content-Type": "application/json"}
    if settings.webhook_secret:
        timestamp = str(int(time.time()))
        headers["X-Timestamp"] = timestamp
        headers["X-Signature"] = sign(settings.webhook_secret.get_secret_value(), timestamp, body)
    try:
        response = httpx2.post(
            str(settings.webhook_url), content=body, headers=headers, timeout=TIMEOUT_SECONDS
        )
        response.raise_for_status()
    except httpx2.HTTPStatusError as error:
        return f"The receiver answered {error.response.status_code}."
    except httpx2.HTTPError as error:
        return f"Could not reach the receiver ({type(error).__name__})."
    return None
