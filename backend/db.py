"""The UnderCover database: one SQLite file."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_PATH = Path(__file__).parent / "undercover.db"

TABLES = [
    "claims",
    "records",
    "sections",
    "decisions",
    "payments",
    "sign_offs",
    "steps",
    "queue_runs",
    "queue_run_claims",
]

SCHEMA = """
CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY,
    position INTEGER NOT NULL,
    data TEXT NOT NULL,
    status TEXT NOT NULL,
    run_id TEXT,
    last_run_error TEXT,
    failed_runs INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE records (
    kind TEXT NOT NULL,
    key TEXT NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (kind, key)
);
CREATE TABLE sections (
    document TEXT NOT NULL,
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (document, number)
);
CREATE TABLE decisions (
    claim_id TEXT PRIMARY KEY REFERENCES claims,
    decision TEXT NOT NULL,
    payout REAL NOT NULL,
    reason TEXT NOT NULL,
    policy_section TEXT NOT NULL,
    customer_message TEXT NOT NULL,
    decided_at TEXT NOT NULL
);
CREATE TABLE payments (
    claim_id TEXT PRIMARY KEY REFERENCES claims,
    amount REAL NOT NULL,
    paid_at TEXT NOT NULL
);
CREATE TABLE sign_offs (
    claim_id TEXT PRIMARY KEY REFERENCES claims,
    handler_id TEXT NOT NULL,
    signed_off_at TEXT NOT NULL
);
CREATE TABLE steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL REFERENCES claims,
    run_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE queue_runs (
    queue_run_id TEXT PRIMARY KEY,
    claim_limit INTEGER NOT NULL,
    status TEXT NOT NULL,
    todos TEXT NOT NULL,
    summary TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE TABLE queue_run_claims (
    queue_run_id TEXT NOT NULL REFERENCES queue_runs,
    claim_id TEXT NOT NULL REFERENCES claims,
    PRIMARY KEY (queue_run_id, claim_id)
);
"""


def path() -> Path:
    """Return the database file, from UNDERCOVER_DB if it's set."""
    return Path(os.getenv("UNDERCOVER_DB", DEFAULT_PATH))


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open the database for one unit of work, committed when it ends."""
    conn = sqlite3.connect(path(), timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def is_seeded() -> bool:
    """Say whether the database has its tables."""
    with connect() as conn:
        found = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'claims'"
        ).fetchone()
    return found is not None


def now() -> str:
    """Return the time now in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")
