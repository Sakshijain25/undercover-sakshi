import { useState } from "react";
import { Link } from "react-router";
import { type Status, listClaims } from "../api";
import { DecisionPill, Pill, StatusPill } from "../components/Pills";
import { STATUSES, STATUS_LABELS, label, money } from "../format";
import { useLoad } from "../useLoad";

export function QueuePage() {
  const { data: claims, error } = useLoad(listClaims);
  const [filter, setFilter] = useState<Status>();

  const count = (status: Status) =>
    claims?.filter((c) => c.status === status).length ?? 0;
  const shown = claims?.filter((c) => !filter || c.status === filter) ?? [];

  return (
    <>
      <section className="hero">
        <h1>Claims queue</h1>
        <p className="tagline">Every claim, and where it stands.</p>
      </section>

      {error && <p className="error">{error}</p>}

      <div className="filters" role="group" aria-label="Show claims">
        <button
          type="button"
          className="pill tone-plain"
          aria-pressed={!filter}
          onClick={() => {
            setFilter(undefined);
          }}
        >
          All <span className="count">{claims?.length ?? 0}</span>
        </button>
        {STATUSES.map((status) => (
          <button
            key={status}
            type="button"
            className={`pill status-${status}`}
            aria-pressed={filter === status}
            onClick={() => {
              setFilter(status);
            }}
          >
            {STATUS_LABELS[status]}{" "}
            <span className="count">{count(status)}</span>
          </button>
        ))}
      </div>

      <div className="card table-card">
        <table className="queue">
          <thead>
            <tr>
              <th>Claim</th>
              <th>Customer</th>
              <th>Type</th>
              <th>Summary</th>
              <th className="num">Claimed</th>
              <th>Status</th>
              <th>Decision</th>
              <th className="num">Payout</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((claim) => (
              <tr key={claim.claim_id}>
                <td>
                  <Link className="mono" to={`/claims/${claim.claim_id}`}>
                    {claim.claim_id}
                  </Link>
                </td>
                <td>{claim.customer_name}</td>
                <td>{label(claim.claim_type)}</td>
                <td className="summary">{claim.summary}</td>
                <td className="num mono">{money(claim.amount_claimed)}</td>
                <td>
                  <span className="pills">
                    <StatusPill status={claim.status} />
                    {claim.last_run_error && (
                      <Pill tone="rose">Last run failed</Pill>
                    )}
                  </span>
                </td>
                <td>
                  {claim.decision && <DecisionPill decision={claim.decision} />}
                </td>
                <td className="num mono">
                  {claim.payout === null ? "" : money(claim.payout)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {claims && shown.length === 0 && (
          <p className="muted empty">No claims here.</p>
        )}
      </div>
    </>
  );
}
