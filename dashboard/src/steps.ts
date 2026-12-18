import type { Step } from "./api";

/** Group a claim's steps by the run they belong to, in order. */
export function byRun(steps: Step[]): Step[][] {
  const runs = new Map<string, Step[]>();
  for (const step of steps) {
    runs.set(step.run_id, [...(runs.get(step.run_id) ?? []), step]);
  }
  return [...runs.values()];
}
