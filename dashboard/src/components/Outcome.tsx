import { type ReactNode, useState } from "react";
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
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard.writeText(decision.customer_message).then(() => {
      setCopied(true);
    });
  };
  return (
    <section className="card" aria-labelledby="the-message">
      <h2 id="the-message">
        Draft message to the customer <Pill tone="lavender">Not sent</Pill>
      </h2>
      <p className="message">{decision.customer_message}</p>
      <button type="button" className="button secondary" onClick={copy}>
        {copied ? "Copied" : "Copy"}
      </button>
    </section>
  );
}

export function PaymentCard({
  claim,
  children,
}: Readonly<{ claim: Claim; children?: ReactNode }>) {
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
      {children}
    </section>
  );
}
