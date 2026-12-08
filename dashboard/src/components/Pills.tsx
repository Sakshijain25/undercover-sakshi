import type { ReactNode } from "react";
import type { DecisionKind, Status } from "../api";
import { DECISION_LABELS, STATUS_LABELS } from "../format";

export function StatusPill({ status }: Readonly<{ status: Status }>) {
  return (
    <span className={`pill status-${status}`}>{STATUS_LABELS[status]}</span>
  );
}

export function DecisionPill({
  decision,
}: Readonly<{ decision: DecisionKind }>) {
  return (
    <span className={`pill decision-${decision}`}>
      {DECISION_LABELS[decision]}
    </span>
  );
}

export function Pill({
  tone,
  children,
}: Readonly<{
  tone: string;
  children: ReactNode;
}>) {
  return <span className={`pill tone-${tone}`}>{children}</span>;
}
