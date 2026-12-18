"""Starting and ending the agent's runs on claims, and putting failed claims right."""

import sqlite3
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import HTTPException

from agent import main as agent
from backend import db
from backend.actions import add_step, money
from backend.models import StepIn
from backend.store import claim_row

MAX_FAILED_RUNS = 2
DONE = {"decline": "declined", "refer": "referred"}


@dataclass
class Queue:
    running: bool = False
    remaining: int = 0


queue = Queue()
queue_lock = threading.Lock()


def in_background(target: Callable[..., object], *args: object) -> None:
    """Run a function in a thread of its own."""
    threading.Thread(target=target, args=args, daemon=True).start()


def start(conn: sqlite3.Connection, claim_id: str, queue_run_id: str) -> str:
    """Move a claim to in progress for a new run, and return the run's id."""
    claim_row(conn, claim_id)
    run_id = str(uuid.uuid4())
    started = conn.execute(
        "UPDATE claims"
        " SET status = 'in_progress', run_id = ?, last_run_error = NULL"
        " WHERE claim_id = ? AND (status = 'waiting' OR status = ?)",
        (run_id, claim_id, "waiting" if queue_run_id else "needs_handler"),
    ).rowcount
    if not started:
        raise HTTPException(409, f"Claim {claim_id} isn't waiting")
    return run_id


def step(
    conn: sqlite3.Connection, claim_id: str, run_id: str, title: str, why: str
) -> None:
    """Add an error step to a claim's run."""
    add_step(
        conn, claim_id, StepIn(run_id=run_id, kind="error", title=title, detail=why)
    )


def fail(conn: sqlite3.Connection, row: sqlite3.Row, reason: str) -> None:
    """Put a claim whose run failed back in the queue, or leave it for a handler."""
    failed_runs = row["failed_runs"] + 1
    status = "needs_handler" if failed_runs >= MAX_FAILED_RUNS else "waiting"
    conn.execute(
        "UPDATE claims SET status = ?, failed_runs = ?, last_run_error = ?"
        " WHERE claim_id = ?",
        (status, failed_runs, reason, row["claim_id"]),
    )
    title = (
        "Run failed, left for a handler"
        if status == "needs_handler"
        else "Run failed, returned to the queue"
    )
    step(conn, row["claim_id"], row["run_id"], title, reason)


def outcome(conn: sqlite3.Connection, claim_id: str) -> str:
    """Say in one line where a claim stands after a run."""
    row = claim_row(conn, claim_id)
    decision = conn.execute(
        "SELECT decision, payout, policy_section FROM decisions WHERE claim_id = ?",
        (claim_id,),
    ).fetchone()
    match row["status"], decision and decision["decision"]:
        case "waiting", _:
            what = (
                f"failed ({row['last_run_error']}), back in the queue"
                f" after {row['failed_runs']} of {MAX_FAILED_RUNS} tries"
            )
        case "needs_handler", _:
            what = f"failed ({row['last_run_error']}), left for a handler"
        case "waiting_for_sign_off", _:
            what = (
                f"approved {money(decision['payout'])},"
                " waiting for a handler's sign-off"
            )
        case "decided", "approve":
            what = f"approved, paid {money(decision['payout'])}"
        case "decided", kind:
            what = f"{DONE[kind]} ({decision['policy_section']})"
        case _:
            what = "in progress"
    return f"{claim_id}: {what}"


def end(conn: sqlite3.Connection, claim_id: str, run_id: str, error: str) -> str:
    """End a claim's run; if it left the claim unfinished, the run failed."""
    row = claim_row(conn, claim_id)
    if row["run_id"] != run_id:
        raise HTTPException(409, f"Run {run_id} isn't claim {claim_id}'s current run")
    if row["status"] == "in_progress":
        decided = conn.execute(
            "SELECT 1 FROM decisions WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        reason = error or (
            "The agent approved the claim but didn't pay it."
            if decided
            else "The agent stopped without recording a decision."
        )
        fail(conn, row, reason)
    return outcome(conn, claim_id)


def run_claim(claim_id: str) -> None:
    """Start the agent on one claim that's waiting or left for a handler."""
    with db.connect() as conn:
        run_id = start(conn, claim_id, "")
    in_background(agent.work, claim_id, run_id)


def work_queue(claim_ids: list[str]) -> None:
    """Work each claim once, in order, skipping any that's no longer waiting."""
    try:
        for claim_id in claim_ids:
            with db.connect() as conn:
                waiting = claim_row(conn, claim_id)["status"] == "waiting"
                run_id = start(conn, claim_id, "") if waiting else ""
            if run_id:
                agent.work(claim_id, run_id)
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
            conn.execute(
                "UPDATE claims SET status = 'waiting', last_run_error = ?"
                " WHERE claim_id = ?",
                ("Interrupted by a restart", row["claim_id"]),
            )
            step(
                conn,
                row["claim_id"],
                row["run_id"] or "",
                "Interrupted by a restart",
                "Interrupted by a restart",
            )
