"""What the application does with invoices. It knows about the database, but not about HTTP."""

import hashlib
import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime

from sqlalchemy import and_, func, or_, select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from invoice_desk.checks import find_issues
from invoice_desk.extraction import Extractor
from invoice_desk.models import Document, Invoice, InvoiceTaxLine, Status
from invoice_desk.schemas import InvoiceData, Issue, Severity
from invoice_desk.tax_id import normalize_tax_id


class InvoiceNotFoundError(Exception):
    pass


class SameFileError(Exception):
    def __init__(self, invoice_id: uuid.UUID) -> None:
        super().__init__("This file was already uploaded.")
        self.invoice_id = invoice_id


class NotAllowedError(Exception):
    """The invoice's status or its issues don't allow the action."""


def add_invoice(session: Session, extractor: Extractor, filename: str, pdf: bytes) -> Invoice:
    sha256 = hashlib.sha256(pdf).hexdigest()
    _raise_if_uploaded(session, sha256)

    data = extractor.extract(pdf)
    invoice = Invoice(
        filename=filename[:255],
        sha256=sha256,
        extractor=extractor.name,
        extracted=data.model_dump(mode="json"),
        document=Document(content=pdf),
    )
    _write_data(invoice, data)
    session.add(invoice)
    try:
        session.commit()
    except IntegrityError:
        # The same file arrived twice while the first one was being read.
        session.rollback()
        _raise_if_uploaded(session, sha256)
        raise
    return invoice


def list_invoices(
    session: Session, status: Status | None, search: str, limit: int, offset: int
) -> tuple[Sequence[Invoice], int]:
    query = select(Invoice)
    if status:
        query = query.where(Invoice.status == status)
    if search:
        query = query.where(
            or_(
                Invoice.supplier_name.icontains(search, autoescape=True),
                Invoice.supplier_tax_id.icontains(search, autoescape=True),
                Invoice.invoice_number.icontains(search, autoescape=True),
            )
        )
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    page = query.order_by(Invoice.created_at.desc(), Invoice.id).limit(limit).offset(offset)
    return session.scalars(page).all(), total


def approved_between(session: Session, start: date | None, end: date | None) -> Sequence[Invoice]:
    query = select(Invoice).where(Invoice.status == Status.APPROVED)
    if start:
        query = query.where(Invoice.issue_date >= start)
    if end:
        query = query.where(Invoice.issue_date <= end)
    return session.scalars(query.order_by(Invoice.issue_date, Invoice.invoice_number)).all()


def get_invoice(session: Session, invoice_id: uuid.UUID, *, lock: bool = False) -> Invoice:
    invoice = session.get(Invoice, invoice_id, with_for_update=lock)
    if invoice is None:
        raise InvoiceNotFoundError
    return invoice


def get_pdf(session: Session, invoice_id: uuid.UUID) -> bytes:
    content = session.scalar(select(Document.content).where(Document.invoice_id == invoice_id))
    if content is None:
        raise InvoiceNotFoundError
    return content


def update_invoice(session: Session, invoice_id: uuid.UUID, data: InvoiceData) -> Invoice:
    invoice = _get_pending(session, invoice_id)
    _write_data(invoice, data)
    session.commit()
    return invoice


def approve_invoice(session: Session, invoice_id: uuid.UUID) -> Invoice:
    invoice = _get_pending(session, invoice_id)
    issues = issues_by_invoice(session, [invoice])[invoice.id]
    if any(issue.severity is Severity.ERROR for issue in issues):
        raise NotAllowedError("Fix the errors before approving the invoice.")
    invoice.status = Status.APPROVED
    invoice.approved_at = datetime.now(UTC)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise NotAllowedError("Another copy of this invoice was approved just now.") from error
    return invoice


def reject_invoice(session: Session, invoice_id: uuid.UUID) -> Invoice:
    invoice = _get_pending(session, invoice_id)
    invoice.status = Status.REJECTED
    session.commit()
    return invoice


def reopen_invoice(session: Session, invoice_id: uuid.UUID) -> Invoice:
    """Undo a rejection. An approval is final: other systems may have received the invoice."""
    invoice = get_invoice(session, invoice_id, lock=True)
    if invoice.status != Status.REJECTED:
        raise NotAllowedError("Only a rejected invoice can be reopened.")
    invoice.status = Status.PENDING
    session.commit()
    return invoice


def read_data(invoice: Invoice) -> InvoiceData:
    return InvoiceData.model_validate(
        {
            field: getattr(invoice, field)
            for field in InvoiceData.model_fields
            if field != "tax_lines"
        }
        | {
            "tax_lines": [
                {"rate": line.rate, "base": line.base, "amount": line.amount}
                for line in invoice.tax_lines
            ]
        }
    )


def issues_by_invoice(
    session: Session, invoices: Sequence[Invoice]
) -> dict[uuid.UUID, list[Issue]]:
    """Check pending invoices. They are checked on every read, so the result is never stale."""
    pending = [invoice for invoice in invoices if invoice.status == Status.PENDING]
    duplicates = _duplicates(session, pending)
    today = datetime.now(UTC).date()
    result: dict[uuid.UUID, list[Issue]] = {invoice.id: [] for invoice in invoices}
    for invoice in pending:
        result[invoice.id] = find_issues(read_data(invoice), today)
        if invoice.id in duplicates:
            result[invoice.id].append(
                Issue(
                    code="duplicate",
                    field="invoice_number",
                    severity=Severity.ERROR,
                    message="There is another invoice with this supplier and number.",
                )
            )
    return result


def _duplicates(session: Session, invoices: Sequence[Invoice]) -> set[uuid.UUID]:
    if not invoices:
        return set()
    other = aliased(Invoice)
    query = (
        select(Invoice.id)
        .join(
            other,
            and_(
                tuple_(other.supplier_tax_id, other.invoice_number)
                == tuple_(Invoice.supplier_tax_id, Invoice.invoice_number),
                other.id != Invoice.id,
                other.status != Status.REJECTED,
            ),
        )
        .where(Invoice.id.in_([invoice.id for invoice in invoices]))
    )
    return set(session.scalars(query))


def _get_pending(session: Session, invoice_id: uuid.UUID) -> Invoice:
    # The lock makes a second request wait, so it sees the status that the first one left.
    invoice = get_invoice(session, invoice_id, lock=True)
    if invoice.status != Status.PENDING:
        raise NotAllowedError(f"The invoice is already {invoice.status}.")
    return invoice


def _raise_if_uploaded(session: Session, sha256: str) -> None:
    if existing := session.scalar(select(Invoice.id).where(Invoice.sha256 == sha256)):
        raise SameFileError(existing)


def _write_data(invoice: Invoice, data: InvoiceData) -> None:
    for field in InvoiceData.model_fields:
        if field != "tax_lines":
            setattr(invoice, field, getattr(data, field))
    # One spelling per ID, or "B-12345674" and "B12345674" wouldn't count as duplicates.
    for field in ("supplier_tax_id", "customer_tax_id"):
        if value := getattr(data, field):
            setattr(invoice, field, normalize_tax_id(value) or value)

    lines = [
        InvoiceTaxLine(position=position, rate=line.rate, base=line.base, amount=line.amount)
        for position, line in enumerate(data.tax_lines)
    ]
    # Update rows that exist: replacing them would insert a primary key before deleting the old one.
    for current, new in zip(invoice.tax_lines, lines, strict=False):
        current.rate, current.base, current.amount = new.rate, new.base, new.amount
    if len(lines) < len(invoice.tax_lines):
        del invoice.tax_lines[len(lines) :]
    else:
        invoice.tax_lines.extend(lines[len(invoice.tax_lines) :])
