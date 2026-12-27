import { useCallback, useEffect, useRef, useState } from "react";
import { type Api, ApiError, type Invoice, type InvoicePage, type Status } from "./api";
import { InvoiceList } from "./InvoiceList";
import { Review } from "./Review";

/** The open invoice lives in the address, so that it can be shared and survives a reload. */
function useSelectedId(): [string | null, (id: string | null) => void] {
  const read = () => /^#\/invoices\/([\w-]+)$/.exec(location.hash)?.[1] ?? null;
  const [id, setId] = useState(read);
  useEffect(() => {
    const update = () => setId(read());
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);
  return [id, (next) => (location.hash = next ? `/invoices/${next}` : "/")];
}

export function Desk({ api, onSignOut }: { api: Api; onSignOut: () => void }) {
  const [selectedId, select] = useSelectedId();
  const [status, setStatus] = useState<Status | "">("pending");
  const [search, setSearch] = useState("");
  const [pageNumber, setPageNumber] = useState(1);
  const [page, setPage] = useState<InvoicePage | null>(null);
  const [version, setVersion] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  const refresh = useCallback(() => setVersion((current) => current + 1), []);
  const report = useCallback(
    (reason: unknown) => {
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      if (reason instanceof ApiError && reason.status === 401) onSignOut();
      else if (reason instanceof ApiError) setNotice(reason.message);
      else setNotice("The server isn't answering. Try again.");
    },
    [onSignOut],
  );

  useEffect(() => {
    const controller = new AbortController();
    // A short wait while typing avoids one request per key.
    const timer = setTimeout(
      () => api.list(status, search, pageNumber, controller.signal).then(setPage, report),
      search ? 250 : 0,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [api, status, search, pageNumber, version, report]);

  async function upload(files: FileList) {
    setUploading(true);
    setNotice("");
    const problems: string[] = [];
    let last: string | undefined;
    // One by one: reading a scan keeps a processor busy.
    for (const file of files) {
      try {
        last = (await api.upload(file)).id;
      } catch (reason) {
        if (reason instanceof ApiError && reason.invoiceId) last = reason.invoiceId;
        if (reason instanceof ApiError) problems.push(`${file.name}: ${reason.message}`);
        else problems.push(`${file.name}: could not be sent.`);
      }
    }
    setUploading(false);
    setNotice(problems.join(" "));
    if (last) select(last);
    refresh();
  }

  async function download() {
    try {
      const url = URL.createObjectURL(await api.file("/invoices/export?format=xlsx"));
      const link = document.createElement("a");
      link.href = url;
      link.download = "invoices.xlsx";
      link.click();
      URL.revokeObjectURL(url);
    } catch (reason) {
      report(reason);
    }
  }

  return (
    <div className={selectedId ? "desk has-selection" : "desk"}>
      <header>
        <h1>Invoice Desk</h1>
        <button onClick={download}>Export approved to Excel</button>
        <button className="primary" disabled={uploading} onClick={() => fileInput.current?.click()}>
          {uploading ? "Reading…" : "Upload PDF"}
        </button>
        <input
          ref={fileInput}
          type="file"
          accept="application/pdf"
          multiple
          hidden
          aria-label="PDF files"
          onChange={(event) => {
            const { files } = event.target;
            if (files?.length) void upload(files).finally(() => (event.target.value = ""));
          }}
        />
      </header>
      <p className="notice" role="status">
        {notice}
      </p>
      <InvoiceList
        page={page}
        pageNumber={pageNumber}
        status={status}
        search={search}
        selectedId={selectedId}
        onPage={setPageNumber}
        onStatus={(next) => {
          setStatus(next);
          setPageNumber(1);
        }}
        onSearch={(next) => {
          setSearch(next);
          setPageNumber(1);
        }}
      />
      {selectedId ? (
        <SelectedInvoice key={selectedId} api={api} id={selectedId} onChange={refresh} onError={report} />
      ) : (
        <main className="empty">
          <p>Upload an invoice, or choose one from the list to review it.</p>
        </main>
      )}
    </div>
  );
}

interface SelectedProps {
  api: Api;
  id: string;
  onChange: () => void;
  onError: (reason: unknown) => void;
}

function SelectedInvoice({ api, id, onChange, onError }: SelectedProps) {
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [pdfUrl, setPdfUrl] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api.get(id, controller.signal).then(setInvoice, onError);
    return () => controller.abort();
  }, [api, id, onError]);

  useEffect(() => {
    // The PDF needs the access key too, so it can't be a plain link.
    const controller = new AbortController();
    let url = "";
    api.file(`/invoices/${id}/pdf`, controller.signal).then((blob) => {
      url = URL.createObjectURL(blob);
      setPdfUrl(url);
    }, onError);
    return () => {
      controller.abort();
      URL.revokeObjectURL(url);
    };
  }, [api, id, onError]);

  if (!invoice) return <main className="empty" aria-busy="true" />;
  return (
    <Review
      api={api}
      invoice={invoice}
      pdfUrl={pdfUrl}
      onChange={(next) => {
        setInvoice(next);
        onChange();
      }}
    />
  );
}
