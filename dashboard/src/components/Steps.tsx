import type { Step } from "../api";
import { time } from "../format";

function byRun(steps: Step[]): Step[][] {
  const runs = new Map<string, Step[]>();
  for (const step of steps) {
    runs.set(step.run_id, [...(runs.get(step.run_id) ?? []), step]);
  }
  return [...runs.values()];
}

export function Steps({
  steps,
  working,
}: Readonly<{ steps: Step[]; working: boolean }>) {
  const runs = byRun(steps);
  return (
    <section className="card" aria-labelledby="the-steps">
      <h2 id="the-steps">The agent's steps</h2>
      {runs.length === 0 && !working && (
        <p className="muted">The agent hasn't worked on this claim yet.</p>
      )}
      {runs.map((run, index) => (
        <div key={run[0]?.run_id} className="run">
          {runs.length > 1 && <h3>Run {index + 1}</h3>}
          <ol className="steps">
            {run.map((step) => (
              <li key={step.step_id} className={`step step-${step.kind}`}>
                <span className="step-title">{step.title}</span>
                <span className="step-time muted">{time(step.created_at)}</span>
                {step.detail && (
                  <details>
                    <summary>Details</summary>
                    <pre>{step.detail}</pre>
                  </details>
                )}
              </li>
            ))}
          </ol>
        </div>
      ))}
      {working && (
        <p className="working" role="status">
          The agent is working
        </p>
      )}
    </section>
  );
}
