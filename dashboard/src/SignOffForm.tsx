import { useState, type SyntheticEvent } from "react";
import { postJson, type Handler } from "./api";
import { useApi } from "./useApi";

interface Props {
  claimId: string;
  onSignedOff: () => void;
}

export function SignOffForm({ claimId, onSignedOff }: Readonly<Props>) {
  const { data: handlers } = useApi<Handler[]>("/api/handlers");
  const [handlerId, setHandlerId] = useState("");
  const [sending, setSending] = useState(false);
  const [refusal, setRefusal] = useState("");

  const signOff = (event: SyntheticEvent) => {
    event.preventDefault();
    setSending(true);
    postJson(`/api/claims/${claimId}/sign-off`, { handler_id: handlerId })
      .then(onSignedOff, (error: unknown) => {
        setRefusal(error instanceof Error ? error.message : String(error));
      })
      .finally(() => {
        setSending(false);
      });
  };

  return (
    <form className="sign-off" aria-label="Handler sign-off" onSubmit={signOff}>
      <h3>Handler sign-off</h3>
      <label htmlFor="handler">Handler</label>
      <select
        id="handler"
        value={handlerId}
        onChange={(event) => {
          setHandlerId(event.target.value);
        }}
      >
        <option value="">Choose your name</option>
        {handlers?.map((handler) => (
          <option key={handler.handler_id} value={handler.handler_id}>
            {handler.name}
          </option>
        ))}
      </select>
      <button type="submit" disabled={!handlerId || sending}>
        Sign off and pay
      </button>
      {refusal && <p role="alert">{refusal}</p>}
    </form>
  );
}
