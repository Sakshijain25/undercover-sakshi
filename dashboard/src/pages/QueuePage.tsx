import { useState } from "react";
import {
  type Status,
  errorMessage,
  getQueue,
  listClaims,
  workQueue,
} from "../api";
import { QueueTable } from "../components/QueueTable";
import { StatusFilters } from "../components/StatusFilters";
import { useLoad } from "../useLoad";

const POLL_MS = 2000;

async function loadQueue() {
  const [claims, queue] = await Promise.all([listClaims(), getQueue()]);
  return { claims, queue };
}

function stillWorking({
  claims,
  queue,
}: Awaited<ReturnType<typeof loadQueue>>) {
  return queue.running || claims.some((c) => c.status === "in_progress");
}

export function QueuePage() {
  const { data, error, reload } = useLoad(loadQueue, stillWorking, POLL_MS);
  const [actionError, setActionError] = useState<string>();
  const [filter, setFilter] = useState<Status>();

  const claims = data?.claims ?? [];
  const running = data?.queue.running ?? false;
  const run = data?.queue.run;
  const waiting = claims.filter((c) => c.status === "waiting").length;
  const shown = claims.filter((c) => !filter || c.status === filter);
  const problem = actionError ?? error;

  const startQueue = () => {
    setActionError(undefined);
    workQueue(waiting).then(reload, (e: unknown) => {
      setActionError(errorMessage(e));
    });
  };

  return (
    <>
      <section className="hero hero-with-action">
        <div>
          <h1>Claims queue</h1>
          <p className="tagline">Every claim, and where it stands.</p>
        </div>
        <div className="hero-action">
          <button
            type="button"
            className="button"
            disabled={running || waiting === 0}
            onClick={startQueue}
          >
            Work the queue
          </button>
          {running && run && (
            <p className="working" role="status">
              Working the queue, {run.claims_worked} of {run.limit} claims
              started
            </p>
          )}
        </div>
      </section>

      {problem && <p className="error">{problem}</p>}

      <StatusFilters claims={claims} filter={filter} onChange={setFilter} />

      <div className="card table-card">
        <QueueTable claims={shown} />
        {data && shown.length === 0 && (
          <p className="muted empty">No claims here.</p>
        )}
      </div>
    </>
  );
}
