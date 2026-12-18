"""Queue runs: the cap on claims, the to-do list and the check for missed claims."""

import json
import sqlite3
import uuid

from fastapi import HTTPException

from backend.db import now
from backend.models import QueueRun, QueueState, Todo


def running_row(conn: sqlite3.Connection, queue_run_id: str) -> sqlite3.Row:
    """Return a queue run that's still going, or answer 404 or 409."""
    row = conn.execute(
        "SELECT * FROM queue_runs WHERE queue_run_id = ?", (queue_run_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"Queue run {queue_run_id} not found")
    if row["status"] != "running":
        raise HTTPException(409, f"Queue run {queue_run_id} has ended")
    return row


def tried(conn: sqlite3.Connection, queue_run_id: str) -> list[str]:
    """Return the claims a queue run has started."""
    return [
        row["claim_id"]
        for row in conn.execute(
            "SELECT claim_id FROM queue_run_claims WHERE queue_run_id = ?",
            (queue_run_id,),
        )
    ]


def waiting(conn: sqlite3.Connection) -> list[str]:
    """Return the waiting claims, in queue order."""
    return [
        row["claim_id"]
        for row in conn.execute(
            "SELECT claim_id FROM claims WHERE status = 'waiting' ORDER BY position"
        )
    ]


def create(conn: sqlite3.Connection, limit: int) -> str:
    """Start a queue run of up to `limit` claims, unless one is going or none wait."""
    if conn.execute("SELECT 1 FROM queue_runs WHERE status = 'running'").fetchone():
        raise HTTPException(409, "The queue is already being worked")
    if not waiting(conn):
        raise HTTPException(409, "No claims are waiting")
    queue_run_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO queue_runs (queue_run_id, claim_limit, status, todos, started_at)"
        " VALUES (?, ?, 'running', '[]', ?)",
        (queue_run_id, limit, now()),
    )
    return queue_run_id


def admit(conn: sqlite3.Connection, queue_run_id: str, claim_id: str) -> None:
    """Count a claim into a queue run, unless the run has reached its limit."""
    row = running_row(conn, queue_run_id)
    claims = tried(conn, queue_run_id)
    if claim_id not in claims and len(claims) >= row["claim_limit"]:
        raise HTTPException(
            409, f"This run's limit of {row['claim_limit']} claims is reached"
        )
    conn.execute(
        "INSERT OR IGNORE INTO queue_run_claims (queue_run_id, claim_id) VALUES (?, ?)",
        (queue_run_id, claim_id),
    )


def write_todos(conn: sqlite3.Connection, queue_run_id: str, todos: list[Todo]) -> None:
    """Replace a queue run's to-do list."""
    running_row(conn, queue_run_id)
    conn.execute(
        "UPDATE queue_runs SET todos = ? WHERE queue_run_id = ?",
        (json.dumps([t.model_dump() for t in todos]), queue_run_id),
    )


def missed(conn: sqlite3.Connection, queue_run_id: str) -> list[str]:
    """Return the waiting claims a queue run should still work."""
    limit = running_row(conn, queue_run_id)["claim_limit"]
    claims = tried(conn, queue_run_id)
    under_limit = len(claims) < limit
    return [c for c in waiting(conn) if c in claims or under_limit]


def stop(
    conn: sqlite3.Connection, queue_run_id: str, status: str, summary: str
) -> None:
    """End a queue run with its summary."""
    conn.execute(
        "UPDATE queue_runs SET status = ?, summary = ?, finished_at = ?"
        " WHERE queue_run_id = ?",
        (status, summary, now(), queue_run_id),
    )


def finish(conn: sqlite3.Connection, queue_run_id: str, summary: str) -> None:
    """Finish a queue run, unless it has left a claim it should work."""
    left = missed(conn, queue_run_id)
    if left:
        raise HTTPException(
            409,
            f"These claims are still waiting and within this run's limit: "
            f"{', '.join(left)}. Work them before you finish.",
        )
    stop(conn, queue_run_id, "finished", summary)


def end(conn: sqlite3.Connection, queue_run_id: str, error: str) -> None:
    """Stop a queue run that ended without finishing; a finished run is left as is."""
    row = conn.execute(
        "SELECT status FROM queue_runs WHERE queue_run_id = ?", (queue_run_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"Queue run {queue_run_id} not found")
    if row["status"] == "running":
        stop(conn, queue_run_id, "stopped", error or "Stopped without a summary")


def state(conn: sqlite3.Connection) -> QueueState:
    """Say whether the queue is being worked, with the latest run and its to-do list."""
    row = conn.execute(
        "SELECT * FROM queue_runs ORDER BY started_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    run = (
        QueueRun(
            queue_run_id=row["queue_run_id"],
            status=row["status"],
            limit=row["claim_limit"],
            claims_worked=len(tried(conn, row["queue_run_id"])),
            todos=json.loads(row["todos"]),
            summary=row["summary"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
        )
        if row
        else None
    )
    return QueueState(
        running=run is not None and run.status == "running",
        waiting=len(waiting(conn)),
        run=run,
    )


def recover(conn: sqlite3.Connection) -> None:
    """Stop the queue runs a restart interrupted."""
    for row in conn.execute(
        "SELECT queue_run_id FROM queue_runs WHERE status = 'running'"
    ).fetchall():
        stop(conn, row["queue_run_id"], "stopped", "Interrupted by a restart")
