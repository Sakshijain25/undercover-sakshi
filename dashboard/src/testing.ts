import { vi } from "vitest";
import type {
  Claim,
  ClaimSummary,
  Customer,
  Decision,
  Handler,
  Policy,
  QueueRun,
  QueueState,
  Step,
} from "./api";

type Route = (init?: RequestInit) => unknown;

export function reply(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

/** Answer fetch calls from routes keyed like "GET /api/claims", and log them. */
export function mockApi(routes: Record<string, Route>): string[] {
  const calls: string[] = [];
  vi.stubGlobal("fetch", (input: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${input}`;
    calls.push(key);
    if (!(key in routes)) {
      return Promise.resolve(reply(404, { detail: `No route for ${key}` }));
    }
    const answer = routes[key](init);
    return Promise.resolve(
      answer instanceof Response ? answer : reply(200, answer),
    );
  });
  return calls;
}

export const SUMMARIES: ClaimSummary[] = [
  {
    claim_id: "CLM-1001",
    customer_name: "Maya Patel",
    claim_type: "trip_delay",
    summary: "Flight home canceled by the airline",
    amount_claimed: 420,
    submitted_on: "2026-06-24",
    status: "waiting",
    decision: null,
    payout: null,
    last_run_error: null,
    failed_runs: 0,
  },
  {
    claim_id: "CLM-1002",
    customer_name: "Daniel Okafor",
    claim_type: "baggage",
    summary: "Suitcase lost on a connecting flight",
    amount_claimed: 1150,
    submitted_on: "2026-06-25",
    status: "decided",
    decision: "decline",
    payout: 0,
    last_run_error: null,
    failed_runs: 0,
  },
  {
    claim_id: "CLM-1003",
    customer_name: "Aiko Tanaka",
    claim_type: "emergency_medical",
    summary: "Hospital visit abroad after a fall",
    amount_claimed: 3800,
    submitted_on: "2026-06-26",
    status: "waiting",
    decision: null,
    payout: null,
    last_run_error: "The agent stopped without recording a decision.",
    failed_runs: 1,
  },
];

export const CLAIM: Claim = {
  claim_id: "CLM-1001",
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight home canceled by the airline",
  story: "My flight home from Rome on June 18 was canceled.",
  items: [
    {
      description: "Airport hotel, one night",
      category: "accommodation",
      amount: 245,
    },
    { description: "Dinner and breakfast", category: "meals", amount: 95 },
    { description: "Taxis", category: "transport", amount: 80 },
  ],
  documents: [
    {
      name: "Meridian Air cancellation notice",
      type: "carrier_report",
      content: "Flight MA 611 was canceled.",
    },
  ],
  amount_claimed: 420,
  status: "waiting",
  last_run_error: null,
  failed_runs: 0,
  decision: null,
  payment: null,
  sign_off: null,
};

export const DECISION: Decision = {
  decision: "approve",
  payout: 420,
  reason: "The delay is covered and the receipts support it.",
  policy_section: "3. Trip Delay",
  customer_message: "Dear Maya, we've approved your claim for $420.00.",
  decided_at: "2026-12-08T10:00:00+00:00",
};

export const DECIDED: Claim = {
  ...CLAIM,
  status: "decided",
  decision: DECISION,
  payment: { amount: 420, paid_at: "2026-12-08T10:00:05+00:00" },
};

export const AWAITING_SIGN_OFF: Claim = {
  ...DECIDED,
  claim_id: "CLM-1012",
  status: "waiting_for_sign_off",
  decision: { ...DECISION, payout: 1500 },
  payment: null,
};

export const POLICY: Policy = {
  policy_id: "POL-2001",
  plan: {
    plan: "premium",
    name: "UnderCover Premium",
    deductible: 50,
    per_item_limit: 300,
  },
  add_ons: [],
  purchased_on: "2026-04-22",
  sold_through: "Meridian Air checkout",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
};

export const CUSTOMER: Customer = {
  customer_id: "CUS-3001",
  name: "Maya Patel",
  email: "maya.patel@example.com",
  customer_since: "2023-04-11",
  previous_claims: [
    {
      claim_id: "CLM-0412",
      filed_on: "2024-08-19",
      claim_type: "baggage_delay",
      summary: "Checked bag arrived 30 hours late in Lisbon",
      outcome: "approved",
      amount_paid: 140,
    },
  ],
};

export const HANDLERS: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
  },
  { handler_id: "HND-02", name: "Marcus Oyelaran", role: "Claims Handler" },
];

export function step(
  step_id: number,
  title: string,
  overrides: Partial<Step> = {},
): Step {
  return {
    step_id,
    claim_id: "CLM-1001",
    run_id: "run-1",
    kind: "action",
    title,
    detail: `${title} detail`,
    created_at: "2026-12-08T10:00:00+00:00",
    ...overrides,
  };
}

/** The routes a claim page needs, for the claim given. */
export function claimRoutes(
  claim: Claim,
  steps: Step[] = [],
): Record<string, Route> {
  return {
    [`GET /api/claims/${claim.claim_id}`]: () => claim,
    [`GET /api/claims/${claim.claim_id}/steps`]: () => steps,
    "GET /api/policies/POL-2001": () => POLICY,
    "GET /api/customers/CUS-3001": () => CUSTOMER,
    "GET /api/handlers": () => HANDLERS,
  };
}

export const RUN: QueueRun = {
  queue_run_id: "run-1",
  status: "running",
  limit: 5,
  claims_worked: 0,
  todos: [],
  summary: null,
  started_at: "2026-12-18T09:00:00+00:00",
  finished_at: null,
};

export const IDLE: QueueState = { running: false, waiting: 2, run: null };

/** The routes the queue page needs. */
export function queueRoutes(
  overrides: Record<string, Route> = {},
): Record<string, Route> {
  return {
    "GET /api/claims": () => SUMMARIES,
    "GET /api/queue": () => IDLE,
    ...overrides,
  };
}
