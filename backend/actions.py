"""Recording decisions, payments, sign-offs and steps, under UnderCover's rules."""

import sqlite3

from fastapi import HTTPException

from backend.db import now
from backend.models import DecisionIn, Status, Step, StepIn
from backend.store import approval_limit, claim_row, record


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00."""
    return f"${amount:,.2f}"


def set_status(conn: sqlite3.Connection, claim_id: str, status: Status) -> None:
    """Move a claim to a new status."""
    conn.execute("UPDATE claims SET status = ? WHERE claim_id = ?", (status, claim_id))


def record_payment(conn: sqlite3.Connection, claim_id: str, amount: float) -> None:
    """Pay a claim and mark it decided."""
    conn.execute(
        "INSERT INTO payments (claim_id, amount, paid_at) VALUES (?, ?, ?)",
        (claim_id, amount, now()),
    )
    set_status(conn, claim_id, "decided")


def record_decision(
    conn: sqlite3.Connection, claim_id: str, decision: DecisionIn
) -> None:
    """Record the one decision on a claim and move it on."""
    claim_row(conn, claim_id)
    if conn.execute(
        "SELECT 1 FROM decisions WHERE claim_id = ?", (claim_id,)
    ).fetchone():
        raise HTTPException(409, f"Claim {claim_id} already has a decision")
    conn.execute(
        "INSERT INTO decisions (claim_id, decision, payout, reason, policy_section,"
        " customer_message, decided_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (claim_id, *decision.model_dump().values(), now()),
    )
    if decision.decision != "approve":
        set_status(conn, claim_id, "decided")
    elif decision.payout > approval_limit(conn):
        set_status(conn, claim_id, "waiting_for_sign_off")
    else:
        set_status(conn, claim_id, "in_progress")


def pay_claim(conn: sqlite3.Connection, claim_id: str, amount: float) -> None:
    """Pay a claim its approved payout, unless it needs a handler's sign-off."""
    claim_row(conn, claim_id)
    decision = conn.execute(
        "SELECT decision, payout FROM decisions WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if decision is None or decision["decision"] != "approve":
        raise HTTPException(409, f"Claim {claim_id} has no approval to pay")
    if conn.execute(
        "SELECT 1 FROM payments WHERE claim_id = ?", (claim_id,)
    ).fetchone():
        raise HTTPException(409, f"Claim {claim_id} has already been paid")
    payout = decision["payout"]
    if round(amount, 2) != round(payout, 2):
        raise HTTPException(
            409,
            f"Payment of {money(amount)} doesn't match the approved payout"
            f" of {money(payout)}",
        )
    limit = approval_limit(conn)
    if payout > limit:
        raise HTTPException(
            409,
            f"Payout of {money(payout)} is over the {money(limit)} approval limit"
            " and needs a handler's sign-off",
        )
    record_payment(conn, claim_id, amount)


def sign_off_claim(conn: sqlite3.Connection, claim_id: str, handler_id: str) -> None:
    """Record a handler's sign-off on a large payout, then pay it."""
    row = claim_row(conn, claim_id)
    handler = record(conn, "handler", handler_id)
    if row["status"] != "waiting_for_sign_off":
        raise HTTPException(409, f"Claim {claim_id} isn't waiting for sign-off")
    if not handler["can_approve_over_limit"]:
        raise HTTPException(
            403, f"{handler['name']} can't sign off payouts over the approval limit"
        )
    conn.execute(
        "INSERT INTO sign_offs (claim_id, handler_id, signed_off_at) VALUES (?, ?, ?)",
        (claim_id, handler_id, now()),
    )
    payout = conn.execute(
        "SELECT payout FROM decisions WHERE claim_id = ?", (claim_id,)
    ).fetchone()["payout"]
    record_payment(conn, claim_id, payout)


def add_step(conn: sqlite3.Connection, claim_id: str, step: StepIn) -> Step:
    """Add one of the agent's steps to a claim."""
    claim_row(conn, claim_id)
    created_at = now()
    cursor = conn.execute(
        "INSERT INTO steps (claim_id, run_id, kind, title, detail, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (claim_id, step.run_id, step.kind, step.title, step.detail, created_at),
    )
    return Step(
        **step.model_dump(),
        step_id=cursor.lastrowid or 0,
        claim_id=claim_id,
        created_at=created_at,
    )


def list_steps(conn: sqlite3.Connection, claim_id: str) -> list[Step]:
    """Return the agent's steps on a claim, in order."""
    claim_row(conn, claim_id)
    rows = conn.execute(
        "SELECT * FROM steps WHERE claim_id = ? ORDER BY step_id", (claim_id,)
    ).fetchall()
    return [Step.model_validate(dict(row)) for row in rows]
