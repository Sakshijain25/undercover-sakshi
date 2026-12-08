import type { Claim, Customer, Policy } from "../api";
import { day, label, money } from "../format";

export function ClaimCard({ claim }: Readonly<{ claim: Claim }>) {
  const total = claim.items.reduce((sum, item) => sum + item.amount, 0);
  return (
    <section className="card" aria-labelledby="the-claim">
      <h2 id="the-claim">The claim</h2>
      <dl className="facts">
        <dt>Type</dt>
        <dd>{label(claim.claim_type)}</dd>
        <dt>Incident</dt>
        <dd>
          {day(claim.incident_date)}, {claim.incident_location}
        </dd>
        <dt>Submitted</dt>
        <dd>{day(claim.submitted_on)}</dd>
      </dl>
      <blockquote className="story">{claim.story}</blockquote>

      <h3>Items claimed</h3>
      <table className="items">
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td className="muted">{label(item.category)}</td>
              <td className="num mono">{money(item.amount)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th colSpan={2}>Total</th>
            <td className="num mono">{money(total)}</td>
          </tr>
        </tfoot>
      </table>

      <h3>Documents</h3>
      <ul className="documents">
        {claim.documents.map((document) => (
          <li key={document.name}>
            <p className="document-name">
              {document.name}{" "}
              <span className="muted">{label(document.type)}</span>
            </p>
            <p>{document.content}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function PolicyCard({ policy }: Readonly<{ policy: Policy }>) {
  return (
    <section className="card" aria-labelledby="the-policy">
      <h2 id="the-policy">
        The policy <span className="mono muted">{policy.policy_id}</span>
      </h2>
      <dl className="facts">
        <dt>Plan</dt>
        <dd>{policy.plan.name}</dd>
        <dt>Add-ons</dt>
        <dd>
          {policy.add_ons.length
            ? policy.add_ons.map((a) => a.name).join(", ")
            : "None"}
        </dd>
        <dt>Trip</dt>
        <dd>
          {policy.trip.destination}, {day(policy.trip.departs_on)} to{" "}
          {day(policy.trip.returns_on)}
        </dd>
        <dt>Trip cost</dt>
        <dd className="mono">{money(policy.trip.trip_cost)}</dd>
        <dt>Travelers</dt>
        <dd>{policy.travelers.join(", ")}</dd>
        <dt>Deductible</dt>
        <dd className="mono">{money(policy.plan.deductible)}</dd>
        <dt>Bought</dt>
        <dd>
          {day(policy.purchased_on)}, through {policy.sold_through}
        </dd>
      </dl>
    </section>
  );
}

export function CustomerCard({ customer }: Readonly<{ customer: Customer }>) {
  return (
    <section className="card" aria-labelledby="the-customer">
      <h2 id="the-customer">The customer</h2>
      <dl className="facts">
        <dt>Name</dt>
        <dd>{customer.name}</dd>
        <dt>Email</dt>
        <dd>{customer.email}</dd>
        <dt>Customer since</dt>
        <dd>{day(customer.customer_since)}</dd>
      </dl>
      <h3>Earlier claims</h3>
      {customer.previous_claims.length === 0 ? (
        <p className="muted">No earlier claims.</p>
      ) : (
        <ul className="history">
          {customer.previous_claims.map((previous) => (
            <li key={previous.claim_id}>
              <span className="mono">{previous.claim_id}</span>{" "}
              <span className="muted">{day(previous.filed_on)}</span>
              <p>
                {previous.summary}. {label(previous.outcome)},{" "}
                <span className="mono">{money(previous.amount_paid)}</span>{" "}
                paid.
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
