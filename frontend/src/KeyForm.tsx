import { useState, type SubmitEvent } from "react";
import { Api, ApiError } from "./api";

export function KeyForm({ onAccept }: { onAccept: (key: string) => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = String(new FormData(event.currentTarget).get("key"));
    setBusy(true);
    try {
      await new Api(key).list("", "", 1, new AbortController().signal);
      onAccept(key);
    } catch (reason) {
      setError(
        reason instanceof ApiError && reason.status === 401
          ? "That key isn't right."
          : "The server isn't answering. Try again.",
      );
      setBusy(false);
    }
  }

  return (
    <main className="key-form">
      <h1>Invoice Desk</h1>
      <form onSubmit={submit}>
        <label htmlFor="key">Access key</label>
        <input id="key" name="key" type="password" autoComplete="current-password" required />
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>
          Enter
        </button>
      </form>
    </main>
  );
}
