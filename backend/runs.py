"""Running the agent on claims in the background, and putting unfinished claims back."""

import sqlite3
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import HTTPException

from agent import main as agent
from backend import db
from backend.actions import add_step
from backend.models import StepIn
from backend.store import claim_row


@dataclass
class Queue:
    running: bool = False
    remaining: int = 0


queue = Queue()
queue_lock = threading.Lock()


def in_background(target: Callable[..., None], *args: object) -> None:
    """Run a function in a thread of its own."""
    threading.Thread(target=target, args=args, daemon=True).start()


def start(claim_id: str) -> str | None:
    """Move a waiting claim to in progress for a new run, and return the run's id."""
    run_id = str(uuid.uuid4())
    with db.connect() as conn:
        started = conn.execute(
            "UPDATE claims"
            " SET status = 'in_progress', run_id = ?, last_run_error = NULL"
            " WHERE claim_id = ? AND status = 'waiting'",
            (run_id, claim_id),
        ).rowcount
    return run_id if started else None


def put_back(
    conn: sqlite3.Connection, claim_id: str, run_id: str, title: str, reason: str
) -> None:
    """Return an unfinished claim to the queue, clearing any unpaid decision."""
    conn.execute("DELETE FROM decisions WHERE claim_id = ?", (claim_id,))
    conn.execute(
        "UPDATE claims SET status = 'waiting', last_run_error = ? WHERE claim_id = ?",
        (reason, claim_id),
    )
    add_step(
        conn,
        claim_id,
        StepIn(run_id=run_id, kind="error", title=title, detail=reason),
    )


def finish(claim_id: str, run_id: str, error: str | None) -> None:
    """Put the claim back in the queue if the run left it in progress."""
    with db.connect() as conn:
        if claim_row(conn, claim_id)["status"] != "in_progress":
            return
        decided = conn.execute(
            "SELECT 1 FROM decisions WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        reason = error or (
            "The agent approved the claim but didn't pay it."
            if decided
            else "The agent stopped without recording a decision."
        )
        put_back(conn, claim_id, run_id, "Run failed, returned to the queue", reason)


def work(claim_id: str, run_id: str) -> None:
    """Run the agent on a claim, then check it didn't leave the claim unfinished."""
    error = None
    try:
        agent.run(claim_id, run_id)
    except Exception as exc:  # any failure must still return the claim to the queue
        error = f"{type(exc).__name__}: {exc}"
    finish(claim_id, run_id, error)


def run_claim(claim_id: str) -> None:
    """Start the agent on a waiting claim."""
    with db.connect() as conn:
        claim_row(conn, claim_id)
    run_id = start(claim_id)
    if run_id is None:
        raise HTTPException(409, f"Claim {claim_id} isn't waiting")
    in_background(work, claim_id, run_id)


def work_queue(claim_ids: list[str]) -> None:
    """Work each claim once, in order, skipping any that's no longer waiting."""
    try:
        for claim_id in claim_ids:
            run_id = start(claim_id)
            if run_id:
                work(claim_id, run_id)
            queue.remaining -= 1
    finally:
        queue.running = False
        queue.remaining = 0


def start_queue() -> None:
    """Start working the waiting claims, unless the queue is already being worked."""
    with queue_lock:
        if queue.running:
            raise HTTPException(409, "The queue is already being worked")
        with db.connect() as conn:
            claim_ids = [
                row["claim_id"]
                for row in conn.execute(
                    "SELECT claim_id FROM claims WHERE status = 'waiting'"
                    " ORDER BY position"
                )
            ]
        if not claim_ids:
            raise HTTPException(409, "No claims are waiting")
        queue.running = True
        queue.remaining = len(claim_ids)
    in_background(work_queue, claim_ids)


def recover() -> None:
    """Return claims left in progress to the queue, since a restart stops every run."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT claim_id, run_id FROM claims WHERE status = 'in_progress'"
        ).fetchall()
        for row in rows:
            put_back(
                conn,
                row["claim_id"],
                row["run_id"] or "",
                "Interrupted by a restart",
                "Interrupted by a restart",
            )
