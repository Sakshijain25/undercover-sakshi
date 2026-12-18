import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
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
  vi.useRealTimers();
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

it("runs the agent on a waiting claim", async () => {
  let started = false;
  const calls = mockApi({
    ...claimRoutes(CLAIM),
    "GET /api/claims/CLM-1001": () =>
      started ? { ...CLAIM, status: "in_progress" } : CLAIM,
    "POST /api/claims/CLM-1001/run": () => {
      started = true;
      return { ...CLAIM, status: "in_progress" };
    },
  });
  renderClaim();
  fireEvent.click(await screen.findByRole("button", { name: "Run agent" }));
  expect(await screen.findByText("In progress")).toBeDefined();
  expect(screen.getByText("The agent is working")).toBeDefined();
  expect(calls).toContain("POST /api/claims/CLM-1001/run");
  expect(screen.queryByRole("button", { name: "Run agent" })).toBeNull();
});

it("says why the agent didn't start", async () => {
  mockApi({
    ...claimRoutes(CLAIM),
    "POST /api/claims/CLM-1001/run": () =>
      reply(409, { detail: "Claim CLM-1001 isn't waiting" }),
  });
  renderClaim();
  fireEvent.click(await screen.findByRole("button", { name: "Run agent" }));
  expect(await screen.findByText("Claim CLM-1001 isn't waiting")).toBeDefined();
});

it("shows the agent's steps as they happen, then stops checking", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const steps = [
    step(1, "Read claim CLM-1001"),
    step(2, "Read policy POL-2001"),
    step(3, "Paid $420.00"),
  ];
  let reads = 0;
  const calls = mockApi({
    ...claimRoutes(CLAIM),
    "GET /api/claims/CLM-1001": () =>
      reads < 3 ? { ...CLAIM, status: "in_progress" } : DECIDED,
    "GET /api/claims/CLM-1001/steps": () => {
      reads += 1;
      return steps.slice(0, reads);
    },
  });
  renderClaim();
  const timeline = await section("The agent's steps");
  expect(timeline.getByText("Read claim CLM-1001")).toBeDefined();
  expect(timeline.queryByText("Read policy POL-2001")).toBeNull();
  await act(() => vi.advanceTimersByTimeAsync(1000));
  expect(await timeline.findByText("Read policy POL-2001")).toBeDefined();
  await act(() => vi.advanceTimersByTimeAsync(1000));
  expect(await timeline.findByText("Paid $420.00")).toBeDefined();
  expect(await screen.findByText("Decided")).toBeDefined();
  const checked = calls.length;
  await act(() => vi.advanceTimersByTimeAsync(5000));
  expect(calls).toHaveLength(checked);
});

it("signs off a large payout as the chosen handler", async () => {
  let body = "";
  mockApi({
    ...claimRoutes(AWAITING_SIGN_OFF),
    "GET /api/claims/CLM-1012": () =>
      body
        ? {
            ...AWAITING_SIGN_OFF,
            status: "decided",
            payment: { amount: 1500, paid_at: "2026-12-08T10:00:05+00:00" },
            sign_off: {
              handler_id: "HND-01",
              handler_name: "Dana Whitfield",
              signed_off_at: "2026-12-08T10:00:05+00:00",
            },
          }
        : AWAITING_SIGN_OFF,
    "POST /api/claims/CLM-1012/sign-off": (init) => {
      body = typeof init?.body === "string" ? init.body : "";
      return {};
    },
  });
  renderClaim("CLM-1012");
  const button = await screen.findByRole("button", {
    name: "Sign off and pay",
  });
  expect(button.hasAttribute("disabled")).toBe(true);
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.change(screen.getByLabelText("Signing off as"), {
    target: { value: "HND-01" },
  });
  expect(button.hasAttribute("disabled")).toBe(false);
  fireEvent.click(button);
  const payment = await section("Payment");
  expect(
    await payment.findByText(/signed off by Dana Whitfield/),
  ).toBeDefined();
  expect(JSON.parse(body)).toEqual({ handler_id: "HND-01" });
  expect(screen.queryByRole("button", { name: "Sign off and pay" })).toBeNull();
});

it("says why a sign-off was refused", async () => {
  mockApi({
    ...claimRoutes(AWAITING_SIGN_OFF),
    "POST /api/claims/CLM-1012/sign-off": () =>
      reply(403, {
        detail: "Priya Raman can't sign off payouts over the approval limit",
      }),
  });
  renderClaim("CLM-1012");
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.change(screen.getByLabelText("Signing off as"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign off and pay" }));
  expect(
    await screen.findByText(
      "Priya Raman can't sign off payouts over the approval limit",
    ),
  ).toBeDefined();
});

it("copies the draft message", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  mockApi(claimRoutes(DECIDED));
  renderClaim();
  fireEvent.click(await screen.findByRole("button", { name: "Copy" }));
  expect(await screen.findByRole("button", { name: "Copied" })).toBeDefined();
  expect(writeText).toHaveBeenCalledWith(DECISION.customer_message);
});

it("shows what the agent read, run by run", async () => {
  mockApi(
    claimRoutes(DECIDED, [
      step(1, "Read claims manual 9. Repeat claims", { kind: "read" }),
      step(2, "Run failed, returned to the queue", { kind: "error" }),
      step(3, "Read policy wording 3. Trip Delay", {
        kind: "read",
        run_id: "run-2",
      }),
      step(4, "Read claim CLM-1001", { run_id: "run-2" }),
    ]),
  );
  renderClaim();
  const read = await section("What the agent read");
  expect(read.getByText("Run 1")).toBeDefined();
  expect(read.getByText("Claims manual 9. Repeat claims")).toBeDefined();
  expect(read.getByText("Policy wording 3. Trip Delay")).toBeDefined();
  expect(read.queryByText(/CLM-1001/)).toBeNull();
  const steps = await section("The agent's steps");
  expect(
    steps.getByText("Read claims manual 9. Repeat claims").closest("li")
      ?.className,
  ).toContain("step-read");
});

it("says when the agent hasn't read anything yet", async () => {
  mockApi(claimRoutes(CLAIM));
  renderClaim();
  const read = await section("What the agent read");
  expect(read.getByText(/hasn't read any sections/)).toBeDefined();
});

it("counts the failed runs", async () => {
  mockApi(claimRoutes({ ...CLAIM, last_run_error: "boom", failed_runs: 1 }));
  renderClaim();
  expect(
    (await screen.findByText(/The agent's last run didn't finish/)).textContent,
  ).toContain("Failed runs: 1 of 2.");
});

it("runs the agent on a claim left for a handler", async () => {
  const calls = mockApi({
    ...claimRoutes({
      ...CLAIM,
      status: "needs_handler",
      last_run_error: "boom",
      failed_runs: 2,
    }),
    "POST /api/claims/CLM-1001/run": () => ({
      ...CLAIM,
      status: "in_progress",
    }),
  });
  renderClaim();
  expect(await screen.findByText("Left for a handler")).toBeDefined();
  expect(
    screen.getByText(/couldn't finish this claim in 2 tries/).textContent,
  ).toContain("Its last run: boom");
  fireEvent.click(screen.getByRole("button", { name: "Run agent" }));
  await vi.waitFor(() => {
    expect(calls).toContain("POST /api/claims/CLM-1001/run");
  });
});
