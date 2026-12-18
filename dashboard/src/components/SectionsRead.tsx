import type { Step } from "../api";
import { label } from "../format";
import { byRun } from "../steps";

export function SectionsRead({ steps }: Readonly<{ steps: Step[] }>) {
  const runs = byRun(steps);
  const read = runs
    .map((run, index) => ({
      number: index + 1,
      sections: run.filter((step) => step.kind === "read"),
    }))
    .filter((run) => run.sections.length > 0);
  return (
    <section className="card" aria-labelledby="sections-read">
      <h2 id="sections-read">What the agent read</h2>
      {read.length === 0 && (
        <p className="muted">
          The agent hasn't read any sections of the wording or the manual yet.
        </p>
      )}
      {read.map((run) => (
        <div key={run.number} className="run">
          {runs.length > 1 && <h3>Run {run.number}</h3>}
          <ul className="sections-read">
            {run.sections.map((step) => (
              <li key={step.step_id}>
                {label(step.title.replace(/^Read /, ""))}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
