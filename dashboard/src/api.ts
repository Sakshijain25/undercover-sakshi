export type Status =
  | "waiting"
  | "in_progress"
  | "waiting_for_sign_off"
  | "decided"
  | "needs_handler";
export type DecisionKind = "approve" | "decline" | "refer";
export type StepKind = "action" | "read" | "refused" | "reply" | "error";
export type TodoStatus = "to_do" | "in_progress" | "done" | "left_for_handler";

export interface ClaimSummary {
  claim_id: string;
  customer_name: string;
  claim_type: string;
  summary: string;
  amount_claimed: number;
  submitted_on: string;
  status: Status;
  decision: DecisionKind | null;
  payout: number | null;
  last_run_error: string | null;
  failed_runs: number;
}

export interface Item {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface Decision {
  decision: DecisionKind;
  payout: number;
  reason: string;
  policy_section: string;
  customer_message: string;
  decided_at: string;
}

export interface Payment {
  amount: number;
  paid_at: string;
}

export interface SignOff {
  handler_id: string;
  handler_name: string;
  signed_off_at: string;
}

export interface Claim {
  claim_id: string;
  policy_id: string;
  customer_id: string;
  customer_name: string;
  claim_type: string;
  submitted_on: string;
  incident_date: string;
  incident_location: string;
  summary: string;
  story: string;
  items: Item[];
  documents: ClaimDocument[];
  amount_claimed: number;
  status: Status;
  last_run_error: string | null;
  failed_runs: number;
  decision: Decision | null;
  payment: Payment | null;
  sign_off: SignOff | null;
}

export interface Plan {
  plan: string;
  name: string;
  deductible: number;
  per_item_limit: number;
}

export interface AddOn {
  add_on: string;
  name: string;
  effect: string;
}

export interface Policy {
  policy_id: string;
  plan: Plan;
  add_ons: AddOn[];
  purchased_on: string;
  sold_through: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
}

export interface PreviousClaim {
  claim_id: string;
  filed_on: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface Customer {
  customer_id: string;
  name: string;
  email: string;
  customer_since: string;
  previous_claims: PreviousClaim[];
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
}

export interface Step {
  step_id: number;
  claim_id: string;
  run_id: string;
  kind: StepKind;
  title: string;
  detail: string;
  created_at: string;
}

export interface Todo {
  content: string;
  claim_id: string;
  status: TodoStatus;
}

export interface QueueRun {
  queue_run_id: string;
  status: "running" | "finished" | "stopped";
  limit: number;
  claims_worked: number;
  todos: Todo[];
  summary: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface QueueState {
  running: boolean;
  waiting: number;
  run: QueueRun | null;
}

export interface Instructions {
  name: string;
  title: string;
  text: string;
}

export class ApiError extends Error {}

function detailOf(body: unknown): string | undefined {
  if (typeof body === "object" && body !== null && "detail" in body) {
    return typeof body.detail === "string" ? body.detail : undefined;
  }
  return undefined;
}

async function request<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(
    `/api${path}`,
    body && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  const answer: unknown = await response.json();
  if (!response.ok) {
    throw new ApiError(detailOf(answer) ?? "Something went wrong");
  }
  return answer as T;
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "The backend isn't answering";
}

export const listClaims = () => request<ClaimSummary[]>("/claims");
export const getClaim = (id: string) => request<Claim>(`/claims/${id}`);
export const listSteps = (id: string) => request<Step[]>(`/claims/${id}/steps`);
export const getPolicy = (id: string) => request<Policy>(`/policies/${id}`);
export const getCustomer = (id: string) =>
  request<Customer>(`/customers/${id}`);
export const listHandlers = () => request<Handler[]>("/handlers");
export const getInstructions = () =>
  request<Instructions[]>("/agent/instructions");
export const getQueue = () => request<QueueState>("/queue");
export const workQueue = (limit: number) =>
  request<QueueState>("/queue/run", { limit });
export const runAgent = (id: string) => request<Claim>(`/claims/${id}/run`, {});
export const signOff = (id: string, handlerId: string) =>
  request<Claim>(`/claims/${id}/sign-off`, { handler_id: handlerId });
