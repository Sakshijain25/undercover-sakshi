import { useCallback } from "react";
import { Link, useParams } from "react-router";
import { getClaim, getCustomer, getPolicy, listSteps } from "../api";
import {
  ClaimCard,
  CustomerCard,
  PolicyCard,
} from "../components/ClaimDetails";
import { DecisionCard, MessageCard, PaymentCard } from "../components/Outcome";
import { Pill, StatusPill } from "../components/Pills";
import { Steps } from "../components/Steps";
import { label } from "../format";
import { useLoad } from "../useLoad";

export function ClaimPage() {
  const { claimId = "" } = useParams();
  const load = useCallback(async () => {
    const claim = await getClaim(claimId);
    const [policy, customer, steps] = await Promise.all([
      getPolicy(claim.policy_id),
      getCustomer(claim.customer_id),
      listSteps(claimId),
    ]);
    return { claim, policy, customer, steps };
  }, [claimId]);
  const { data: loaded, error } = useLoad(load);

  if (!loaded) {
    return (
      <>
        <Link className="back" to="/">
          Back to the queue
        </Link>
        {error && <p className="error">{error}</p>}
      </>
    );
  }

  const { claim, policy, customer, steps } = loaded;
  return (
    <>
      <Link className="back" to="/">
        Back to the queue
      </Link>
      <header className="claim-header">
        <div>
          <p className="mono eyebrow">{claim.claim_id}</p>
          <h1>{claim.summary}</h1>
          <p className="muted">
            {claim.customer_name}, {label(claim.claim_type)}
          </p>
        </div>
        <span className="pills">
          <StatusPill status={claim.status} />
          {claim.last_run_error && <Pill tone="rose">Last run failed</Pill>}
        </span>
      </header>
      {error && <p className="error">{error}</p>}
      {claim.last_run_error && (
        <p className="alert">
          The agent's last run didn't finish this claim: {claim.last_run_error}
        </p>
      )}

      <div className="columns">
        <div className="column">
          <ClaimCard claim={claim} />
          <PolicyCard policy={policy} />
          <CustomerCard customer={customer} />
        </div>
        <div className="column">
          <DecisionCard decision={claim.decision} />
          {claim.decision && <MessageCard decision={claim.decision} />}
          <PaymentCard claim={claim} />
          <Steps steps={steps} working={claim.status === "in_progress"} />
        </div>
      </div>
    </>
  );
}
