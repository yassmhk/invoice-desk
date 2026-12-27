"""Database tables."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import ForeignKey, Index, LargeBinary, Numeric, String, func, text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

Money = Numeric(12, 2)
Timestamp = TIMESTAMP(timezone=True)


class Base(DeclarativeBase):
    pass


class Status(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(10), default=Status.PENDING)
    created_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    approved_at: Mapped[datetime | None] = mapped_column(Timestamp)

    filename: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    extractor: Mapped[str] = mapped_column(String(50))
    extracted: Mapped[dict[str, Any]] = mapped_column(JSONB)
    """What the extractor returned, never edited, to see what people had to correct."""

    supplier_name: Mapped[str | None] = mapped_column(String(200))
    supplier_tax_id: Mapped[str | None] = mapped_column(String(200))
    customer_tax_id: Mapped[str | None] = mapped_column(String(200))
    invoice_number: Mapped[str | None] = mapped_column(String(200))
    issue_date: Mapped[date | None]
    due_date: Mapped[date | None]
    currency: Mapped[str] = mapped_column(String(3))
    withholding: Mapped[Decimal] = mapped_column(Money)
    total: Mapped[Decimal | None] = mapped_column(Money)

    webhook_delivered_at: Mapped[datetime | None] = mapped_column(Timestamp)
    webhook_error: Mapped[str | None] = mapped_column(String(300))

    tax_lines: Mapped[list["InvoiceTaxLine"]] = relationship(
        cascade="all, delete-orphan", order_by="InvoiceTaxLine.position", lazy="selectin"
    )
    document: Mapped["Document"] = relationship(cascade="all, delete-orphan", lazy="raise")

    __table_args__ = (
        # Two people may approve two copies at the same moment. Only the database can stop that.
        Index(
            "uq_invoices_approved_number",
            "supplier_tax_id",
            "invoice_number",
            unique=True,
            postgresql_where=text("status = 'approved'"),
        ),
        Index("ix_invoices_status_created", "status", "created_at"),
    )


class InvoiceTaxLine(Base):
    __tablename__ = "invoice_tax_lines"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(primary_key=True)
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    base: Mapped[Decimal] = mapped_column(Money)
    amount: Mapped[Decimal] = mapped_column(Money)


class Document(Base):
    """The original PDF, in its own table so that listing invoices never loads it."""

    __tablename__ = "documents"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), primary_key=True
    )
    content: Mapped[bytes] = mapped_column(LargeBinary)
