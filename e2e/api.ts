import { type APIRequestContext, expect } from "@playwright/test";

/** Record a decision through the API, as the agent would. */
export async function decide(
  request: APIRequestContext,
  claimId: string,
  decision: string,
  payout: number,
) {
  const response = await request.post(`/api/claims/${claimId}/decision`, {
    data: {
      decision,
      payout,
      reason: "The wording covers the loss and the documents support it.",
      policy_section: "5. Baggage and Personal Effects",
      customer_message: "Dear customer, we've approved your claim.",
    },
  });
  expect(response.ok()).toBe(true);
}

/** Record one of the agent's steps through the API. */
export async function addStep(
  request: APIRequestContext,
  claimId: string,
  kind: string,
  title: string,
) {
  const response = await request.post(`/api/claims/${claimId}/steps`, {
    data: { run_id: "e2e", kind, title, detail: "" },
  });
  expect(response.ok()).toBe(true);
}
