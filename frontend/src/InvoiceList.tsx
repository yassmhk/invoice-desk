import type { Invoice, InvoicePage, Status } from "./api";
import { formatAmount, formatDate } from "./format";

interface Props {
  page: InvoicePage | null;
  pageNumber: number;
  status: Status | "";
  search: string;
  selectedId: string | null;
  onPage: (page: number) => void;
  onStatus: (status: Status | "") => void;
  onSearch: (search: string) => void;
}

export function InvoiceList(props: Props) {
  const { page, pageNumber } = props;
  const pages = page ? Math.max(1, Math.ceil(page.total / page.page_size)) : 1;
  return (
    <nav aria-label="Invoices">
      <div className="filters">
        <input
          type="search"
          placeholder="Search"
          aria-label="Search by supplier, tax ID or number"
          value={props.search}
          onChange={(event) => props.onSearch(event.target.value)}
        />
        <select
          aria-label="Status"
          value={props.status}
          onChange={(event) => props.onStatus(event.target.value as Status | "")}
        >
          <option value="pending">To review</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
          <option value="">All</option>
        </select>
      </div>
      {page?.items.length === 0 && <p className="hint">No invoices here.</p>}
      <ul>
        {page?.items.map((invoice) => (
          <li key={invoice.id}>
            <Row invoice={invoice} isSelected={invoice.id === props.selectedId} />
          </li>
        ))}
      </ul>
      {pages > 1 && (
        <div className="pages">
          <button disabled={pageNumber === 1} onClick={() => props.onPage(pageNumber - 1)}>
            Previous
          </button>
          <span>
            {pageNumber} of {pages}
          </span>
          <button disabled={pageNumber >= pages} onClick={() => props.onPage(pageNumber + 1)}>
            Next
          </button>
        </div>
      )}
    </nav>
  );
}

function Row({ invoice, isSelected }: { invoice: Invoice; isSelected: boolean }) {
  const { data } = invoice;
  return (
    <a href={`#/invoices/${invoice.id}`} aria-current={isSelected || undefined}>
      <strong>{data.supplier_name ?? invoice.filename}</strong>
      <span className="amount">{data.total && formatAmount(data.total, data.currency)}</span>
      <span>{data.issue_date ? formatDate(data.issue_date) : "No date"}</span>
      <State invoice={invoice} />
    </a>
  );
}

function State({ invoice }: { invoice: Invoice }) {
  if (invoice.status !== "pending") {
    return <span className={`state ${invoice.status}`}>{invoice.status}</span>;
  }
  const errors = invoice.issues.filter((issue) => issue.severity === "error").length;
  if (errors > 0) {
    return <span className="state error">{errors === 1 ? "1 error" : `${errors} errors`}</span>;
  }
  return <span className="state ready">ready</span>;
}
