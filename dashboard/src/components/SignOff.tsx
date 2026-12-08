import { useState } from "react";
import { errorMessage, listHandlers, signOff } from "../api";
import { money } from "../format";
import { useLoad } from "../useLoad";

export function SignOffPanel({
  claimId,
  payout,
  onSignedOff,
}: Readonly<{ claimId: string; payout: number; onSignedOff: () => void }>) {
  const { data: handlers } = useLoad(listHandlers);
  const [handlerId, setHandlerId] = useState("");
  const [error, setError] = useState<string>();

  const submit = () => {
    setError(undefined);
    signOff(claimId, handlerId).then(onSignedOff, (e: unknown) => {
      setError(errorMessage(e));
    });
  };

  return (
    <div className="sign-off">
      <p>
        The agent approved <span className="mono">{money(payout)}</span>, which
        is over the approval limit.
      </p>
      <label htmlFor="handler">Signing off as</label>
      <div className="sign-off-row">
        <select
          id="handler"
          value={handlerId}
          onChange={(e) => {
            setHandlerId(e.target.value);
          }}
        >
          <option value="">Choose a handler</option>
          {handlers?.map((handler) => (
            <option key={handler.handler_id} value={handler.handler_id}>
              {handler.name}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="button"
          disabled={!handlerId}
          onClick={submit}
        >
          Sign off and pay
        </button>
      </div>
      {error && <p className="error">{error}</p>}
    </div>
  );
}
