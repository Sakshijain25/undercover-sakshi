import { Link } from "react-router";
import type { ClaimSummary } from "../api";
import { label, money } from "../format";
import { DecisionPill, Pill, StatusPill } from "./Pills";

export function QueueTable({ claims }: Readonly<{ claims: ClaimSummary[] }>) {
  return (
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
        {claims.map((claim) => (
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
  );
}
