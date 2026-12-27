export type Status = "pending" | "approved" | "rejected";

export interface TaxLine {
  rate: string;
  base: string;
  amount: string;
}

/** Amounts travel as strings: a JavaScript number can't hold every decimal exactly. */
export interface InvoiceData {
  supplier_name: string | null;
  supplier_tax_id: string | null;
  customer_tax_id: string | null;
  invoice_number: string | null;
  issue_date: string | null;
  due_date: string | null;
  currency: string;
  tax_lines: TaxLine[];
  withholding: string;
  total: string | null;
}

export interface Issue {
  code: string;
  field: keyof InvoiceData;
  severity: "error" | "warning";
  message: string;
}

export interface Invoice {
  id: string;
  status: Status;
  filename: string;
  created_at: string;
  extractor: string;
  data: InvoiceData;
  issues: Issue[];
  corrected_fields: (keyof InvoiceData)[];
  webhook_delivered_at: string | null;
  webhook_error: string | null;
}

export interface InvoicePage {
  items: Invoice[];
  total: number;
  page_size: number;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** Set when the uploaded file is already in the system. */
    readonly invoiceId?: string,
  ) {
    super(message);
  }
}

interface ValidationProblem {
  loc: (string | number)[];
  msg: string;
}

/** FastAPI sends a text for our own errors, and a list of problems when a field isn't valid. */
export function errorMessage(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return (detail as ValidationProblem[])
      .map(({ loc, msg }) => `${loc.slice(1).join(" ").replaceAll("_", " ")}: ${msg}`)
      .join(". ");
  }
  return "Something went wrong. Try again.";
}

export type Action = "approve" | "reject" | "reopen" | "webhook";

export class Api {
  constructor(private readonly key: string) {}

  list(status: Status | "", search: string, page: number, signal: AbortSignal): Promise<InvoicePage> {
    const query = new URLSearchParams({ search, page: String(page) });
    if (status) query.set("status", status);
    return this.json(`/invoices?${query}`, { signal });
  }

  get(id: string, signal: AbortSignal): Promise<Invoice> {
    return this.json(`/invoices/${id}`, { signal });
  }

  upload(file: File): Promise<Invoice> {
    const body = new FormData();
    body.set("file", file);
    return this.json("/invoices", { method: "POST", body });
  }

  save(id: string, data: InvoiceData): Promise<Invoice> {
    return this.json(`/invoices/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  }

  run(id: string, action: Action): Promise<Invoice> {
    return this.json(`/invoices/${id}/${action}`, { method: "POST" });
  }

  async file(path: string, signal?: AbortSignal): Promise<Blob> {
    return (await this.fetch(path, { signal })).blob();
  }

  private async json<T>(path: string, init: RequestInit): Promise<T> {
    return (await this.fetch(path, init)).json() as Promise<T>;
  }

  private async fetch(path: string, init: RequestInit): Promise<Response> {
    const headers = new Headers(init.headers);
    headers.set("X-API-Key", this.key);
    const response = await fetch(`/api${path}`, { ...init, headers });
    if (response.ok) return response;
    const body = (await response.json().catch(() => ({}))) as {
      detail?: unknown;
      invoice_id?: string;
    };
    throw new ApiError(response.status, errorMessage(body.detail), body.invoice_id);
  }
}
