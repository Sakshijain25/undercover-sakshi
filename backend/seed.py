"""Rebuild the database from UnderCover's business data in data/."""

import json
import re
from pathlib import Path
from typing import Any

from backend import db

DATA = Path(__file__).parent.parent / "data"


def load(name: str) -> Any:
    """Read one JSON file from data/."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


DOCUMENTS = {
    "policy-wording": "policy_wording.md",
    "claims-manual": "claims_manual.md",
}


def sections(text: str) -> list[tuple[int, str, str]]:
    """Split a document at its numbered headings; the text before them is 0."""
    parts = re.split(r"^(?=## )", text, flags=re.MULTILINE)
    found = [(0, parts[0].splitlines()[0].removeprefix("# "), parts[0].strip())]
    for part in parts[1:]:
        number, title = part.splitlines()[0].removeprefix("## ").split(". ", 1)
        found.append((int(number), title, part.strip()))
    return found


def seed() -> dict[str, int]:
    """Drop every table and load the records again, with every claim waiting."""
    claims = load("claims.json")
    plans = load("plans.json")
    records = [
        *[("policy", p["policy_id"], p) for p in load("policies.json")],
        *[("customer", c["customer_id"], c) for c in load("customers.json")],
        *[("handler", h["handler_id"], h) for h in load("handlers.json")],
        *[("plan", p["plan"], p) for p in plans["plans"]],
        *[("add_on", a["add_on"], a) for a in plans["add_ons"]],
        ("setting", "deductible_applies_to", plans["deductible_applies_to"]),
        ("setting", "company", load("company.json")),
        (
            "document",
            "policy_wording",
            (DATA / "policy_wording.md").read_text(encoding="utf-8"),
        ),
    ]
    with db.connect() as conn:
        for table in db.TABLES:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.executescript(db.SCHEMA)
        conn.executemany(
            "INSERT INTO claims (claim_id, position, data, status)"
            " VALUES (?, ?, ?, 'waiting')",
            [
                (
                    c["claim_id"],
                    i,
                    json.dumps({k: v for k, v in c.items() if k != "status"}),
                )
                for i, c in enumerate(claims)
            ],
        )
        conn.executemany(
            "INSERT INTO records (kind, key, data) VALUES (?, ?, ?)",
            [(kind, key, json.dumps(data)) for kind, key, data in records],
        )
        conn.executemany(
            "INSERT INTO sections (document, number, title, text) VALUES (?, ?, ?, ?)",
            [
                (document, *section)
                for document, name in DOCUMENTS.items()
                for section in sections((DATA / name).read_text(encoding="utf-8"))
            ],
        )
    kinds = [kind for kind, _, _ in records]
    return {
        "claims": len(claims),
        "policies": kinds.count("policy"),
        "customers": kinds.count("customer"),
        "handlers": kinds.count("handler"),
    }


def main() -> None:
    """Seed the database and say what went in."""
    counts = seed()
    print(
        f"Seeded {counts['claims']} claims, {counts['policies']} policies, "
        f"{counts['customers']} customers, {counts['handlers']} handlers"
    )


if __name__ == "__main__":
    main()
