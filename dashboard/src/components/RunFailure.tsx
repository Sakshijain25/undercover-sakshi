import type { Claim } from "../api";

const MAX_FAILED_RUNS = 2;

export function RunFailure({ claim }: Readonly<{ claim: Claim }>) {
  if (claim.status === "needs_handler") {
    return (
      <p className="alert">
        The agent couldn't finish this claim in {claim.failed_runs} tries, so
        it's left for a handler. Its last run: {claim.last_run_error}
      </p>
    );
  }
  if (!claim.last_run_error) {
    return null;
  }
  return (
    <p className="alert">
      The agent's last run didn't finish this claim: {claim.last_run_error}
      {claim.failed_runs > 0 &&
        ` Failed runs: ${String(claim.failed_runs)} of ${String(MAX_FAILED_RUNS)}.`}
    </p>
  );
}
