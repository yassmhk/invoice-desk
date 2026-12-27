"""HTTP interface."""

import secrets
import uuid
from collections.abc import Iterator
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from invoice_desk import export, service, webhook
from invoice_desk.config import Settings, get_settings
from invoice_desk.extraction import Extractor, RulesExtractor, UnreadablePdfError
from invoice_desk.models import Invoice, Status
from invoice_desk.schemas import InvoiceData, Issue

PAGE_SIZE = 25


class InvoiceOut(BaseModel):
    id: uuid.UUID
    status: Status
    filename: str
    created_at: datetime
    approved_at: datetime | None
    extractor: str
    data: InvoiceData
    issues: list[Issue]
    corrected_fields: list[str]
    """Fields whose value is no longer what the extractor read."""
    webhook_delivered_at: datetime | None
    webhook_error: str | None


class InvoicePage(BaseModel):
    items: list[InvoiceOut]
    total: int
    page_size: int = PAGE_SIZE


def _session(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as session:
        yield session


def _extractor(request: Request) -> Extractor:
    extractor: Extractor = request.app.state.extractor
    return extractor


def _require_api_key(
    request: Request,
    key: Annotated[str | None, Depends(APIKeyHeader(name="X-API-Key", auto_error=False))],
) -> None:
    settings: Settings = request.app.state.settings
    # compare_digest takes the same time for any wrong key, so timing gives nothing away.
    if key is None or not secrets.compare_digest(
        key.encode(), settings.api_key.get_secret_value().encode()
    ):
        raise HTTPException(401, "Missing or wrong API key.")


SessionDep = Annotated[Session, Depends(_session)]
ExtractorDep = Annotated[Extractor, Depends(_extractor)]

router = APIRouter(prefix="/api", dependencies=[Depends(_require_api_key)])


# These handlers are plain functions, not async: FastAPI runs them in a thread pool, so reading a
# PDF or waiting for the database doesn't block other requests.
@router.post("/invoices", status_code=201)
def upload(
    file: UploadFile, request: Request, session: SessionDep, extractor: ExtractorDep
) -> InvoiceOut:
    limit = request.app.state.settings.max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, "The file is too big.")
    # The content decides: the name and the type sent by the browser can say anything.
    if not content.startswith(b"%PDF-"):
        raise HTTPException(415, "Only PDF files are accepted.")
    invoice = service.add_invoice(session, extractor, file.filename or "invoice.pdf", content)
    return _out(session, invoice)


@router.get("/invoices")
def list_invoices(
    session: SessionDep,
    status: Status | None = None,
    search: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
) -> InvoicePage:
    invoices, total = service.list_invoices(
        session, status, search.strip(), PAGE_SIZE, (page - 1) * PAGE_SIZE
    )
    issues = service.issues_by_invoice(session, invoices)
    items = [_to_out(invoice, issues[invoice.id]) for invoice in invoices]
    return InvoicePage(items=items, total=total)


@router.get("/invoices/export", response_class=Response)
def export_approved(
    session: SessionDep,
    file_format: Annotated[Literal["xlsx", "csv"], Query(alias="format")] = "xlsx",
    start: date | None = None,
    end: date | None = None,
) -> Response:
    invoices = service.approved_between(session, start, end)
    if file_format == "csv":
        content, media_type = export.to_csv(invoices), "text/csv; charset=utf-8"
    else:
        content = export.to_xlsx(invoices)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    disposition = f'attachment; filename="invoices.{file_format}"'
    return Response(content, media_type=media_type, headers={"Content-Disposition": disposition})


@router.get("/invoices/{invoice_id}")
def read(invoice_id: uuid.UUID, session: SessionDep) -> InvoiceOut:
    return _out(session, service.get_invoice(session, invoice_id))


@router.get("/invoices/{invoice_id}/pdf", response_class=Response)
def read_pdf(invoice_id: uuid.UUID, session: SessionDep) -> Response:
    return Response(service.get_pdf(session, invoice_id), media_type="application/pdf")


@router.put("/invoices/{invoice_id}")
def update(invoice_id: uuid.UUID, data: InvoiceData, session: SessionDep) -> InvoiceOut:
    return _out(session, service.update_invoice(session, invoice_id, data))


@router.post("/invoices/{invoice_id}/approve")
def approve(
    invoice_id: uuid.UUID, request: Request, session: SessionDep, tasks: BackgroundTasks
) -> InvoiceOut:
    invoice = service.approve_invoice(session, invoice_id)
    # After the response: a slow receiver must not keep the reviewer waiting.
    state = request.app.state
    tasks.add_task(webhook.deliver, state.settings, state.sessions, invoice_id)
    return _out(session, invoice)


@router.post("/invoices/{invoice_id}/webhook")
def resend_webhook(invoice_id: uuid.UUID, request: Request, session: SessionDep) -> InvoiceOut:
    state = request.app.state
    if state.settings.webhook_url is None:
        raise HTTPException(409, "No webhook is configured.")
    if service.get_invoice(session, invoice_id).status != Status.APPROVED:
        raise HTTPException(409, "Only approved invoices are sent.")
    webhook.deliver(state.settings, state.sessions, invoice_id)
    session.expire_all()
    return _out(session, service.get_invoice(session, invoice_id))


@router.post("/invoices/{invoice_id}/reject")
def reject(invoice_id: uuid.UUID, session: SessionDep) -> InvoiceOut:
    return _out(session, service.reject_invoice(session, invoice_id))


@router.post("/invoices/{invoice_id}/reopen")
def reopen(invoice_id: uuid.UUID, session: SessionDep) -> InvoiceOut:
    return _out(session, service.reopen_invoice(session, invoice_id))


def _out(session: Session, invoice: Invoice) -> InvoiceOut:
    return _to_out(invoice, service.issues_by_invoice(session, [invoice])[invoice.id])


def _to_out(invoice: Invoice, issues: list[Issue]) -> InvoiceOut:
    data = service.read_data(invoice)
    extracted = InvoiceData.model_validate(invoice.extracted)
    return InvoiceOut(
        id=invoice.id,
        status=Status(invoice.status),
        filename=invoice.filename,
        created_at=invoice.created_at,
        approved_at=invoice.approved_at,
        extractor=invoice.extractor,
        data=data,
        issues=issues,
        corrected_fields=[
            field
            for field in InvoiceData.model_fields
            if getattr(data, field) != getattr(extracted, field)
        ],
        webhook_delivered_at=invoice.webhook_delivered_at,
        webhook_error=invoice.webhook_error,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Invoice Desk")
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    app.state.settings = settings
    app.state.sessions = sessionmaker(engine, expire_on_commit=False)
    app.state.extractor = RulesExtractor()
    app.include_router(router)

    @app.get("/health")
    def health(session: SessionDep) -> dict[str, str]:
        session.connection()
        return {"status": "ok"}

    @app.exception_handler(service.InvoiceNotFoundError)
    def not_found(request: Request, error: Exception) -> JSONResponse:
        return JSONResponse({"detail": "Invoice not found."}, 404)

    @app.exception_handler(service.NotAllowedError)
    def not_allowed(request: Request, error: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 409)

    @app.exception_handler(service.SameFileError)
    def same_file(request: Request, error: service.SameFileError) -> JSONResponse:
        content = {"detail": str(error), "invoice_id": str(error.invoice_id)}
        return JSONResponse(content, 409)

    @app.exception_handler(UnreadablePdfError)
    def unreadable(request: Request, error: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 422)

    # Last, because it answers every path that is left.
    if settings.static_dir:
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True))
    return app
