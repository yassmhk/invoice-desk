import { useState, type ReactNode, type SubmitEvent } from "react";
import {
  type Action,
  type Api,
  ApiError,
  type Invoice,
  type InvoiceData,
  type Issue,
  type TaxLine,
} from "./api";
import { type FormValues, fromForm, toForm } from "./form";

interface Props {
  api: Api;
  invoice: Invoice;
  pdfUrl: string;
  onChange: (invoice: Invoice) => void;
}

type TextField = Exclude<keyof FormValues, "tax_lines">;

export function Review({ api, invoice, pdfUrl, onChange }: Props) {
  const [form, setForm] = useState(() => toForm(invoice.data));
  const [edited, setEdited] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const isPending = invoice.status === "pending";
  const hasErrors = invoice.issues.some((issue) => issue.severity === "error");

  function edit(changes: Partial<FormValues>) {
    setForm((current) => ({ ...current, ...changes }));
    setEdited(true);
  }

  async function send(request: () => Promise<Invoice>) {
    setBusy(true);
    setError("");
    try {
      const next = await request();
      setForm(toForm(next.data));
      setEdited(false);
      onChange(next);
    } catch (reason) {
      setError(
        reason instanceof ApiError ? reason.message : "The server isn't answering. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  const run = (action: Action) => send(() => api.run(invoice.id, action));

  function save(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    void send(() => api.save(invoice.id, fromForm(form)));
  }

  function field(name: TextField, label: string, type: "text" | "date" = "text") {
    return (
      <Field
        name={name}
        label={label}
        issues={invoice.issues}
        corrected={invoice.corrected_fields.includes(name)}
      >
        {(describedBy) => (
          <input
            id={name}
            type={type}
            value={form[name]}
            aria-invalid={hasError(invoice.issues, name) || undefined}
            aria-describedby={describedBy}
            onChange={(event) => edit({ [name]: event.target.value })}
          />
        )}
      </Field>
    );
  }

  return (
    <main className="review">
      <div className="document">
        <a className="back" href="#/">
          Back to the list
        </a>
        {pdfUrl && (
          <>
            {/* Chrome and Edge read these options: only the page, as wide as the space. */}
            <iframe title="Original PDF" src={`${pdfUrl}#toolbar=0&navpanes=0&view=FitH`} />
            <a className="open-pdf" href={pdfUrl} target="_blank" rel="noreferrer">
              Open the PDF
            </a>
          </>
        )}
      </div>
      <form onSubmit={save}>
        <fieldset disabled={!isPending || busy}>
          <legend>{invoice.filename}</legend>
          {field("supplier_name", "Supplier")}
          <div className="pair">
            {field("supplier_tax_id", "Supplier tax ID")}
            {field("customer_tax_id", "Customer tax ID")}
          </div>
          <div className="pair">
            {field("invoice_number", "Invoice number")}
            {field("currency", "Currency")}
          </div>
          <div className="pair">
            {field("issue_date", "Issue date", "date")}
            {field("due_date", "Due date", "date")}
          </div>
          <TaxLines
            lines={form.tax_lines}
            issues={invoice.issues}
            corrected={invoice.corrected_fields.includes("tax_lines")}
            onChange={(tax_lines) => edit({ tax_lines })}
          />
          <div className="pair">
            {field("withholding", "Withholding (IRPF)")}
            {field("total", "Total")}
          </div>
        </fieldset>
        <div className="actions">
          {error && <p role="alert">{error}</p>}
          {isPending && (
            <>
              <button type="button" disabled={busy} onClick={() => run("reject")}>
                Reject
              </button>
              {edited ? (
                <button className="primary" disabled={busy}>
                  Save and check
                </button>
              ) : (
                <button
                  type="button"
                  className="primary"
                  disabled={busy || hasErrors}
                  onClick={() => run("approve")}
                >
                  Approve
                </button>
              )}
            </>
          )}
          {invoice.status === "rejected" && (
            <>
              <p>Rejected. It won&apos;t be exported.</p>
              <button type="button" disabled={busy} onClick={() => run("reopen")}>
                Reopen
              </button>
            </>
          )}
          {invoice.status === "approved" && <p>Approved.</p>}
          {invoice.webhook_error && (
            <>
              <p role="alert">Not sent to the other system. {invoice.webhook_error}</p>
              <button type="button" disabled={busy} onClick={() => run("webhook")}>
                Send again
              </button>
            </>
          )}
        </div>
      </form>
    </main>
  );
}

function hasError(issues: Issue[], field: keyof InvoiceData): boolean {
  return issues.some((issue) => issue.field === field && issue.severity === "error");
}

interface FieldProps {
  name: keyof InvoiceData;
  label: string;
  issues: Issue[];
  corrected: boolean;
  children: (describedBy: string | undefined) => ReactNode;
}

function Field({ name, label, issues, corrected, children }: FieldProps) {
  const own = issues.filter((issue) => issue.field === name);
  return (
    <div className="field">
      <label htmlFor={name}>{label}</label>
      {corrected && <span className="corrected">edited</span>}
      {children(own.length > 0 ? `${name}-issues` : undefined)}
      <Issues id={`${name}-issues`} issues={own} />
    </div>
  );
}

function Issues({ id, issues }: { id: string; issues: Issue[] }) {
  if (issues.length === 0) return null;
  return (
    <ul className="issues" id={id}>
      {issues.map((issue) => (
        <li key={issue.message} className={issue.severity}>
          {issue.message}
        </li>
      ))}
    </ul>
  );
}

interface TaxLinesProps {
  lines: TaxLine[];
  issues: Issue[];
  corrected: boolean;
  onChange: (lines: TaxLine[]) => void;
}

const TAX_COLUMNS = [
  ["rate", "VAT %"],
  ["base", "Base"],
  ["amount", "VAT"],
] as const;

function TaxLines({ lines, issues, corrected, onChange }: TaxLinesProps) {
  const own = issues.filter((issue) => issue.field === "tax_lines");
  return (
    <div className="field">
      <table aria-describedby={own.length > 0 ? "tax_lines-issues" : undefined}>
        <thead>
          <tr>
            {TAX_COLUMNS.map(([key, label]) => (
              <th key={key} scope="col">
                {label}
              </th>
            ))}
            <td>{corrected && <span className="corrected">edited</span>}</td>
          </tr>
        </thead>
        <tbody>
          {lines.map((line, index) => (
            // Lines have no identity of their own, and every value comes from the state.
            <tr key={index}>
              {TAX_COLUMNS.map(([key, label]) => (
                <td key={key}>
                  <input
                    aria-label={`${label}, line ${index + 1}`}
                    inputMode="decimal"
                    required
                    value={line[key]}
                    onChange={(event) =>
                      onChange(lines.with(index, { ...line, [key]: event.target.value }))
                    }
                  />
                </td>
              ))}
              <td>
                <button
                  type="button"
                  aria-label={`Remove line ${index + 1}`}
                  onClick={() => onChange(lines.toSpliced(index, 1))}
                >
                  ×
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <Issues id="tax_lines-issues" issues={own} />
      <button
        type="button"
        className="add"
        onClick={() => onChange([...lines, { rate: "21", base: "", amount: "" }])}
      >
        Add VAT line
      </button>
    </div>
  );
}
