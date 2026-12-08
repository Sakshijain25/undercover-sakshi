import type { Claim, Decision } from "../api";
import { money, time } from "../format";
import { DecisionPill, Pill } from "./Pills";

export function DecisionCard({
  decision,
}: Readonly<{ decision: Decision | null }>) {
  return (
    <section className="card" aria-labelledby="the-decision">
      <h2 id="the-decision">The agent's decision</h2>
      {decision ? (
        <>
          <p className="decision-line">
            <DecisionPill decision={decision.decision} />
            <span className="amount mono">{money(decision.payout)}</span>
          </p>
          <p>{decision.reason}</p>
          <p className="muted">Policy section: {decision.policy_section}</p>
        </>
      ) : (
        <p className="muted">The agent hasn't decided this claim yet.</p>
      )}
    </section>
  );
}

export function MessageCard({ decision }: Readonly<{ decision: Decision }>) {
  return (
    <section className="card" aria-labelledby="the-message">
      <h2 id="the-message">
        Draft message to the customer <Pill tone="lavender">Not sent</Pill>
      </h2>
      <p className="message">{decision.customer_message}</p>
    </section>
  );
}

export function PaymentCard({ claim }: Readonly<{ claim: Claim }>) {
  const { payment, sign_off: signOff } = claim;
  let body;
  if (payment) {
    body = (
      <p>
        Paid <span className="mono">{money(payment.amount)}</span> on{" "}
        {time(payment.paid_at)}
        {signOff && <>, signed off by {signOff.handler_name}</>}.
      </p>
    );
  } else if (claim.status === "waiting_for_sign_off") {
    body = <p>Payment waits for a handler's sign-off.</p>;
  } else {
    body = <p className="muted">Nothing has been paid.</p>;
  }
  return (
    <section className="card" aria-labelledby="the-payment">
      <h2 id="the-payment">Payment</h2>
      {body}
    </section>
  );
}
