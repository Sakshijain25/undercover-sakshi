"""Reading UnderCover's records from the database."""

import json
import sqlite3
from typing import Any

from fastapi import HTTPException

from backend.models import (
    Claim,
    ClaimSummary,
    Customer,
    Handler,
    Policy,
    Section,
    SectionHeading,
)

LABELS = {"policy": "Policy", "customer": "Customer", "handler": "Handler"}


def record(conn: sqlite3.Connection, kind: str, key: str) -> Any:
    """Return one record of a kind, or answer 404."""
    row = conn.execute(
        "SELECT data FROM records WHERE kind = ? AND key = ?", (kind, key)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"{LABELS.get(kind, kind)} {key} not found")
    return json.loads(row["data"])


def claim_row(conn: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    """Return a claim's row, or answer 404."""
    row = conn.execute(
        "SELECT * FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"Claim {claim_id} not found")
    return row


def list_claims(conn: sqlite3.Connection) -> list[ClaimSummary]:
    """Return the queue in order, with each claim's customer and decision."""
    rows = conn.execute(
        """
        SELECT c.data, c.status, c.last_run_error, c.failed_runs,
               d.decision, d.payout,
               json_extract(cu.data, '$.name') AS customer_name
        FROM claims c
        JOIN records cu
          ON cu.kind = 'customer' AND cu.key = json_extract(c.data, '$.customer_id')
        LEFT JOIN decisions d USING (claim_id)
        ORDER BY c.position
        """
    ).fetchall()
    return [
        ClaimSummary.model_validate({**json.loads(row["data"]), **dict(row)})
        for row in rows
    ]


def get_claim(conn: sqlite3.Connection, claim_id: str) -> Claim:
    """Return a claim in full, with its decision, sign-off and payment."""
    row = claim_row(conn, claim_id)
    data = json.loads(row["data"])
    decision = conn.execute(
        "SELECT * FROM decisions WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    payment = conn.execute(
        "SELECT * FROM payments WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    sign_off = conn.execute(
        "SELECT * FROM sign_offs WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    return Claim.model_validate(
        {
            **data,
            "customer_name": record(conn, "customer", data["customer_id"])["name"],
            "status": row["status"],
            "last_run_error": row["last_run_error"],
            "failed_runs": row["failed_runs"],
            "decision": dict(decision) if decision else None,
            "payment": dict(payment) if payment else None,
            "sign_off": {
                **dict(sign_off),
                "handler_name": record(conn, "handler", sign_off["handler_id"])["name"],
            }
            if sign_off
            else None,
        }
    )


def get_policy(conn: sqlite3.Connection, policy_id: str) -> Policy:
    """Return a policy with its plan's limits and its add-ons in full."""
    policy = record(conn, "policy", policy_id)
    plan = record(conn, "plan", policy["plan"])
    return Policy.model_validate(
        {
            **policy,
            "plan": {
                **plan,
                "deductible_applies_to": record(
                    conn, "setting", "deductible_applies_to"
                ),
            },
            "add_ons": [record(conn, "add_on", a) for a in policy["add_ons"]],
        }
    )


def get_customer(conn: sqlite3.Connection, customer_id: str) -> Customer:
    """Return a customer with their claim history."""
    return Customer.model_validate(record(conn, "customer", customer_id))


def list_handlers(conn: sqlite3.Connection) -> list[Handler]:
    """Return the claims handlers."""
    rows = conn.execute(
        "SELECT data FROM records WHERE kind = 'handler' ORDER BY key"
    ).fetchall()
    return [Handler.model_validate_json(row["data"]) for row in rows]


def list_sections(conn: sqlite3.Connection, document: str) -> list[SectionHeading]:
    """Return a document's contents: its numbered sections."""
    rows = conn.execute(
        "SELECT document, number, title FROM sections WHERE document = ?"
        " ORDER BY number",
        (document,),
    ).fetchall()
    return [SectionHeading.model_validate(dict(row)) for row in rows]


def read_section(conn: sqlite3.Connection, document: str, number: int) -> Section:
    """Return one section of a document, or answer 404."""
    row = conn.execute(
        "SELECT * FROM sections WHERE document = ? AND number = ?", (document, number)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"Section {number} of {document} not found")
    return Section.model_validate(dict(row))


def approval_limit(conn: sqlite3.Connection) -> float:
    """Return the payout over which a handler must sign off."""
    return record(conn, "setting", "company")["payout_approval_limit"]
