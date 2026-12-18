import { useCallback, useState } from "react";
import { Link, useParams } from "react-router";
import {
  type Claim,
  type Status,
  errorMessage,
  getClaim,
  getCustomer,
  getPolicy,
  listSteps,
  runAgent,
} from "../api";
import {
  ClaimCard,
  CustomerCard,
  PolicyCard,
} from "../components/ClaimDetails";
import { DecisionCard, MessageCard, PaymentCard } from "../components/Outcome";
import { Pill, StatusPill } from "../components/Pills";
import { RunFailure } from "../components/RunFailure";
import { SectionsRead } from "../components/SectionsRead";
import { SignOffPanel } from "../components/SignOff";
import { Steps } from "../components/Steps";
import { label } from "../format";
import { useLoad } from "../useLoad";

const RUNNABLE = new Set<Status>(["waiting", "needs_handler"]);

function inProgress({ claim }: { claim: Claim }) {
  return claim.status === "in_progress";
}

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
  const { data: loaded, error, reload } = useLoad(load, inProgress);
  const [actionError, setActionError] = useState<string>();

  const start = () => {
    setActionError(undefined);
    runAgent(claimId).then(reload, (e: unknown) => {
      setActionError(errorMessage(e));
    });
  };

  const problem = actionError ?? error;
  if (!loaded) {
    return (
      <>
        <Link className="back" to="/">
          Back to the queue
        </Link>
        {problem && <p className="error">{problem}</p>}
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
        <div className="claim-actions">
          <span className="pills">
            <StatusPill status={claim.status} />
            {claim.last_run_error && <Pill tone="rose">Last run failed</Pill>}
          </span>
          {RUNNABLE.has(claim.status) && (
            <button type="button" className="button" onClick={start}>
              Run agent
            </button>
          )}
        </div>
      </header>
      {problem && <p className="error">{problem}</p>}
      <RunFailure claim={claim} />

      <div className="columns">
        <div className="column">
          <ClaimCard claim={claim} />
          <PolicyCard policy={policy} />
          <CustomerCard customer={customer} />
        </div>
        <div className="column">
          <DecisionCard decision={claim.decision} />
          {claim.decision && <MessageCard decision={claim.decision} />}
          <PaymentCard claim={claim}>
            {claim.status === "waiting_for_sign_off" && claim.decision && (
              <SignOffPanel
                claimId={claim.claim_id}
                payout={claim.decision.payout}
                onSignedOff={reload}
              />
            )}
          </PaymentCard>
          <SectionsRead steps={steps} />
          <Steps steps={steps} working={claim.status === "in_progress"} />
        </div>
      </div>
    </>
  );
}
