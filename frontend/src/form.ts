import type { InvoiceData, TaxLine } from "./api";

/** The form keeps everything as text, exactly as typed, and converts it when saving. */
export interface FormValues {
  supplier_name: string;
  supplier_tax_id: string;
  customer_tax_id: string;
  invoice_number: string;
  issue_date: string;
  due_date: string;
  currency: string;
  withholding: string;
  total: string;
  tax_lines: TaxLine[];
}

export function toForm(data: InvoiceData): FormValues {
  return {
    supplier_name: data.supplier_name ?? "",
    supplier_tax_id: data.supplier_tax_id ?? "",
    customer_tax_id: data.customer_tax_id ?? "",
    invoice_number: data.invoice_number ?? "",
    issue_date: data.issue_date ?? "",
    due_date: data.due_date ?? "",
    currency: data.currency,
    withholding: data.withholding,
    total: data.total ?? "",
    tax_lines: data.tax_lines.map((line) => ({ ...line })),
  };
}

export function fromForm(form: FormValues): InvoiceData {
  return {
    supplier_name: form.supplier_name.trim() || null,
    supplier_tax_id: form.supplier_tax_id.trim() || null,
    customer_tax_id: form.customer_tax_id.trim() || null,
    invoice_number: form.invoice_number.trim() || null,
    issue_date: form.issue_date || null,
    due_date: form.due_date || null,
    currency: form.currency.trim().toUpperCase(),
    withholding: normalizeAmount(form.withholding) || "0.00",
    total: normalizeAmount(form.total) || null,
    tax_lines: form.tax_lines.map((line) => ({
      rate: normalizeAmount(line.rate),
      base: normalizeAmount(line.base),
      amount: normalizeAmount(line.amount),
    })),
  };
}

/** Accept "1.234,56" and "1,234.56": the last separator is the decimal one. */
export function normalizeAmount(text: string): string {
  const compact = text.replace(/[\s€$£]/g, "");
  const last = Math.max(compact.lastIndexOf(","), compact.lastIndexOf("."));
  if (last === -1) return compact;
  return `${compact.slice(0, last).replace(/[.,]/g, "")}.${compact.slice(last + 1)}`;
}
