import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import {
  AWAITING_SIGN_OFF,
  CLAIM,
  DECIDED,
  DECISION,
  claimRoutes,
  mockApi,
  reply,
  step,
} from "../testing";
import { ClaimPage } from "./ClaimPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderClaim(claimId = "CLM-1001") {
  render(
    <MemoryRouter initialEntries={[`/claims/${claimId}`]}>
      <Routes>
        <Route path="/claims/:claimId" element={<ClaimPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

async function section(name: string) {
  return within(await screen.findByRole("region", { name }));
}

it("shows the claim in full", async () => {
  mockApi(claimRoutes(CLAIM));
  renderClaim();
  expect(
    await screen.findByRole("heading", {
      name: "Flight home canceled by the airline",
    }),
  ).toBeDefined();
  const claim = await section("The claim");
  expect(claim.getByText(CLAIM.story)).toBeDefined();
  expect(claim.getByText("Airport hotel, one night")).toBeDefined();
  expect(claim.getByText("$245.00")).toBeDefined();
  expect(claim.getByText("$420.00")).toBeDefined();
  expect(claim.getByText("Meridian Air cancellation notice")).toBeDefined();
  expect(claim.getByText("Jun 18, 2026, Rome, Italy")).toBeDefined();
});

it("shows the policy and the customer's history", async () => {
  mockApi(claimRoutes(CLAIM));
  renderClaim();
  const policy = await section("The policy POL-2001");
  expect(policy.getByText("UnderCover Premium")).toBeDefined();
  expect(policy.getByText("None")).toBeDefined();
  const customer = await section("The customer");
  expect(customer.getByText("CLM-0412")).toBeDefined();
  expect(customer.getByText("$140.00")).toBeDefined();
});

it("shows a claim the agent hasn't worked yet", async () => {
  mockApi(claimRoutes(CLAIM));
  renderClaim();
  expect(await screen.findByText("Waiting")).toBeDefined();
  expect(
    screen.getByText("The agent hasn't decided this claim yet."),
  ).toBeDefined();
  expect(screen.getByText("Nothing has been paid.")).toBeDefined();
  expect(
    screen.getByText("The agent hasn't worked on this claim yet."),
  ).toBeDefined();
  expect(screen.queryByText("Not sent")).toBeNull();
});

it("shows the decision, the draft message and the payment", async () => {
  mockApi(claimRoutes(DECIDED));
  renderClaim();
  const decision = await section("The agent's decision");
  expect(decision.getByText("Approved")).toBeDefined();
  expect(decision.getByText("$420.00")).toBeDefined();
  expect(decision.getByText(DECISION.reason)).toBeDefined();
  expect(decision.getByText("Policy section: 3. Trip Delay")).toBeDefined();
  const message = await section("Draft message to the customer Not sent");
  expect(message.getByText(DECISION.customer_message)).toBeDefined();
  const payment = await section("Payment");
  expect(payment.getByText(/^Paid/).textContent).toMatch(
    /^Paid \$420\.00 on Dec 8, 2026/,
  );
});

it("shows who signed off a large payout", async () => {
  mockApi(
    claimRoutes({
      ...AWAITING_SIGN_OFF,
      status: "decided",
      payment: { amount: 1500, paid_at: "2026-12-08T10:00:05+00:00" },
      sign_off: {
        handler_id: "HND-01",
        handler_name: "Dana Whitfield",
        signed_off_at: "2026-12-08T10:00:05+00:00",
      },
    }),
  );
  renderClaim("CLM-1012");
  const payment = await section("Payment");
  expect(payment.getByText(/signed off by Dana Whitfield/)).toBeDefined();
});

it("shows a payment waiting for sign-off", async () => {
  mockApi(claimRoutes(AWAITING_SIGN_OFF));
  renderClaim("CLM-1012");
  const payment = await section("Payment");
  expect(
    payment.getByText("Payment waits for a handler's sign-off."),
  ).toBeDefined();
});

it("shows the agent's steps, run by run", async () => {
  mockApi(
    claimRoutes(DECIDED, [
      step(1, "Read claim CLM-1001"),
      step(2, "Run failed, returned to the queue", { kind: "error" }),
      step(3, "Read claim CLM-1001", { run_id: "run-2" }),
      step(4, "Paid $420.00", { run_id: "run-2" }),
    ]),
  );
  renderClaim();
  const steps = await section("The agent's steps");
  expect(steps.getByText("Run 1")).toBeDefined();
  expect(steps.getByText("Run 2")).toBeDefined();
  expect(steps.getByText("Paid $420.00")).toBeDefined();
  expect(
    steps.getByText("Run failed, returned to the queue").closest("li")
      ?.className,
  ).toContain("step-error");
});

it("shows why the last run failed", async () => {
  mockApi(claimRoutes({ ...CLAIM, last_run_error: "RuntimeError: timed out" }));
  renderClaim();
  expect(await screen.findByText("Last run failed")).toBeDefined();
  expect(
    screen.getByText(/The agent's last run didn't finish this claim/)
      .textContent,
  ).toContain("RuntimeError: timed out");
});

it("says when a claim doesn't exist", async () => {
  mockApi({
    "GET /api/claims/CLM-9999": () =>
      reply(404, { detail: "Claim CLM-9999 not found" }),
  });
  renderClaim("CLM-9999");
  expect(await screen.findByText("Claim CLM-9999 not found")).toBeDefined();
});
