import { Link } from "react-router";
import type { QueueRun, TodoStatus } from "../api";
import { time } from "../format";
import { Pill } from "./Pills";

const TODO_LABELS: Record<TodoStatus, string> = {
  to_do: "To do",
  in_progress: "In progress",
  done: "Done",
  left_for_handler: "Left for a handler",
};

const TODO_TONES: Record<TodoStatus, string> = {
  to_do: "periwinkle",
  in_progress: "butter",
  done: "mint",
  left_for_handler: "rose",
};

const RUN_LABELS: Record<QueueRun["status"], [string, string]> = {
  running: ["Running", "butter"],
  finished: ["Finished", "mint"],
  stopped: ["Stopped", "rose"],
};

export function RunCard({ run }: Readonly<{ run: QueueRun }>) {
  const [runLabel, runTone] = RUN_LABELS[run.status];
  return (
    <section className="card" aria-labelledby="this-run">
      <div className="run-head">
        <h2 id="this-run">This run</h2>
        <Pill tone={runTone}>{runLabel}</Pill>
      </div>
      <p className="muted">
        {run.claims_worked} of {run.limit} claims worked, started{" "}
        {time(run.started_at)}
      </p>
      {run.todos.length === 0 && (
        <p className="muted">
          {run.status === "running"
            ? "The agent is planning its work."
            : "The agent kept no to-do list."}
        </p>
      )}
      <ol className="todos" aria-label="The agent's to-do list">
        {run.todos.map((todo) => (
          <li key={`${todo.claim_id} ${todo.content}`} className="todo">
            <Pill tone={TODO_TONES[todo.status]}>
              {TODO_LABELS[todo.status]}
            </Pill>
            <span>{todo.content}</span>
            {todo.claim_id && (
              <Link className="mono" to={`/claims/${todo.claim_id}`}>
                {todo.claim_id}
              </Link>
            )}
          </li>
        ))}
      </ol>
      {run.summary && <p className="run-summary">{run.summary}</p>}
    </section>
  );
}
