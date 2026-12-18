import { useState } from "react";
import type { QueueRun } from "../api";

export function WorkQueue({
  waiting,
  run,
  onStart,
}: Readonly<{
  waiting: number;
  run: QueueRun | null | undefined;
  onStart: (limit: number) => void;
}>) {
  const [limit, setLimit] = useState<number>();
  const claimsToWork = limit ?? waiting;
  const running = run?.status === "running";
  const valid = Number.isInteger(claimsToWork) && claimsToWork > 0;
  return (
    <div className="hero-action">
      <div className="limit">
        <label htmlFor="limit">Claims to work</label>
        <input
          id="limit"
          type="number"
          min={1}
          max={waiting}
          value={Number.isNaN(claimsToWork) ? "" : claimsToWork}
          onChange={(e) => {
            setLimit(e.target.valueAsNumber);
          }}
        />
        <button
          type="button"
          className="button"
          disabled={running || waiting === 0 || !valid}
          onClick={() => {
            onStart(claimsToWork);
          }}
        >
          Work the queue
        </button>
      </div>
      {running && (
        <p className="working" role="status">
          Working the queue, {run.claims_worked} of {run.limit} claims started
        </p>
      )}
    </div>
  );
}
