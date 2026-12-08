import type { ClaimSummary, Status } from "../api";
import { STATUSES, STATUS_LABELS } from "../format";

export function StatusFilters({
  claims,
  filter,
  onChange,
}: Readonly<{
  claims: ClaimSummary[];
  filter: Status | undefined;
  onChange: (filter: Status | undefined) => void;
}>) {
  return (
    <div className="filters" role="group" aria-label="Show claims">
      <button
        type="button"
        className="pill tone-plain"
        aria-pressed={!filter}
        onClick={() => {
          onChange(undefined);
        }}
      >
        All <span className="count">{claims.length}</span>
      </button>
      {STATUSES.map((status) => (
        <button
          key={status}
          type="button"
          className={`pill status-${status}`}
          aria-pressed={filter === status}
          onClick={() => {
            onChange(status);
          }}
        >
          {STATUS_LABELS[status]}{" "}
          <span className="count">
            {claims.filter((c) => c.status === status).length}
          </span>
        </button>
      ))}
    </div>
  );
}
