import { useMemo, useState } from "react";
import { Api } from "./api";
import { Desk } from "./Desk";
import { KeyForm } from "./KeyForm";

const STORAGE = "invoice-desk-key";

export function App() {
  // sessionStorage: the key is forgotten when the tab is closed.
  const [key, setKey] = useState(() => sessionStorage.getItem(STORAGE));
  const api = useMemo(() => (key ? new Api(key) : null), [key]);

  if (!api) {
    return (
      <KeyForm
        onAccept={(accepted) => {
          sessionStorage.setItem(STORAGE, accepted);
          setKey(accepted);
        }}
      />
    );
  }
  return (
    <Desk
      api={api}
      onSignOut={() => {
        sessionStorage.removeItem(STORAGE);
        setKey(null);
      }}
    />
  );
}
