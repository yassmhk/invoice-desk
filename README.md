# Invoice Desk

[Leer en español](README.es.md)

Upload supplier invoices as PDF, let the app read them, fix what doesn't add up, and export the approved ones to Excel.

![An invoice next to the data read from it. The total is marked because it doesn't match the VAT.](docs/review.png)

This is a portfolio project. It hasn't been used by a real business, and every company and invoice in it is made up.

## What it does

- Reads text PDFs and scans, in Spanish and English.
- Checks Spanish tax IDs, VAT for each rate, income tax withheld (IRPF), totals, dates and duplicates.
- Shows the PDF next to the data. An invoice with errors can't be approved.
- Exports approved invoices to Excel or CSV, and can send each one to a signed webhook.

## Run it

You need Docker.

```sh
cp .env.example .env   # then set both values
docker compose up --build
```

Open <http://localhost:8000> and enter your `API_KEY`. There are invoices to try in [`backend/samples/pdf`](backend/samples/pdf). The API documentation is at `/docs`.

## How it works

```mermaid
flowchart LR
    PDF --> Layout[Words with positions, or OCR] --> Rules[Labels and patterns] --> Data
    Data --> Checks --> Review[Person reviews] --> Approved
    Review -- edits --> Checks
    Approved --> Excel
    Approved --> Webhook
```

| Folder | What it holds |
| --- | --- |
| `backend/src/invoice_desk/extraction` | From PDF to data: layout, OCR and rules |
| `backend/src/invoice_desk/checks.py` | What makes an invoice wrong |
| `backend/src/invoice_desk/service.py` | Upload, edit, approve and reject |
| `backend/src/invoice_desk/api.py` | HTTP interface |
| `backend/samples` | Generator of sample invoices, and accuracy measurement |
| `frontend/src` | Review screen in React and TypeScript |

Stack: Python, FastAPI, SQLAlchemy, PostgreSQL, Tesseract, React, TypeScript and Vite.

## Decisions

- **Extraction never corrects a figure.** It copies what is printed and the checks report what doesn't match. Guessing would hide the mistakes that the app exists to find.
- **Positions, not plain text.** A wide gap between words starts a new cell, so the supplier isn't mixed with the customer printed beside it.
- **Money is never a float.** It's `Decimal` in Python, `NUMERIC` in PostgreSQL and text in the browser.
- **Issues aren't stored.** They are worked out on every read, so they can't be out of date when another invoice changes.
- **The database has the last word on duplicates.** Two people can approve two copies at the same time, and only a unique index stops that.
- **PDFs live in PostgreSQL.** There is one thing to back up. With many thousands of files, object storage would be a better place.
- **Exported text can't become a formula.** The supplier decides what a PDF says, so a name such as `=HYPERLINK(...)` is saved as text.

## Limits

- The rules get all 60 fields of the 6 sample invoices right. They were written with those samples in view, so expect less with real invoices. `samples/evaluate.py` measures it.
- When a business prints a trade name above its legal name, the rules take the trade name.
- There is one shared key and no user accounts, so the app doesn't record who approved an invoice.
- PDFs are read during the upload, up to 20 pages each. A larger volume would need a queue.
- The webhook makes one attempt. If it fails, the screen shows it and offers to send it again.
- Put it behind HTTPS before using it outside your computer.

## Development

You need [uv](https://docs.astral.sh/uv/), Node.js 22, PostgreSQL and Tesseract with Spanish.

```sh
cd backend
createdb invoice_desk
export DATABASE_URL=postgresql+psycopg://localhost/invoice_desk API_KEY=local-development-key
uv run alembic upgrade head
uv run uvicorn --factory invoice_desk.api:create_app --reload

cd frontend   # in another terminal
npm install
npm run dev
```

Tests need databases of their own, **because they empty them**:

```sh
cd backend && TEST_DATABASE_URL=postgresql+psycopg://localhost/invoice_desk_test uv run pytest
cd frontend && npm test
cd frontend && npm run build && E2E_DATABASE_URL=postgresql+psycopg://localhost/invoice_desk_e2e npm run e2e
```
