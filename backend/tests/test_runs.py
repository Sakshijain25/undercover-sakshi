import threading
from contextlib import nullcontext

import pytest
from fastapi.testclient import TestClient

from agent import main as agent
from agent.tests.stub import APPROVE_AND_PAY, decision, failing, script
from backend import db, runs
from backend.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def api(monkeypatch):
    monkeypatch.setattr(agent, "backend", lambda: nullcontext(client))


@pytest.fixture
def held(monkeypatch):
    """Hold background work so the test can run it when it chooses."""
    work = []
    monkeypatch.setattr(
        runs, "in_background", lambda target, *args: work.append((target, args))
    )
    return work


@pytest.fixture
def at_once(monkeypatch):
    """Run background work straight away, before the request answers."""
    monkeypatch.setattr(runs, "in_background", lambda target, *args: target(*args))


def decline(claim_id):
    client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": "decline",
            "payout": 0,
            "reason": "r",
            "policy_section": "s",
            "customer_message": "m",
        },
    )


def claim(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()


def steps(claim_id):
    return client.get(f"/api/claims/{claim_id}/steps").json()


def test_run_agent_starts_a_waiting_claim(held):
    response = client.post("/api/claims/CLM-1001/run")
    assert response.status_code == 202
    assert response.json()["status"] == "in_progress"
    assert len(held) == 1


def test_run_agent_needs_a_waiting_claim(held):
    decline("CLM-1001")
    response = client.post("/api/claims/CLM-1001/run")
    assert response.status_code == 409
    assert response.json() == {"detail": "Claim CLM-1001 isn't waiting"}
    assert client.post("/api/claims/CLM-9999/run").status_code == 404
    assert held == []


def test_a_run_with_a_stub_model_decides_the_claim(at_once, monkeypatch):
    monkeypatch.setattr(agent, "model", lambda: script(*APPROVE_AND_PAY))
    client.post("/api/claims/CLM-1001/run")
    assert claim("CLM-1001")["status"] == "decided"
    assert steps("CLM-1001")[-1]["title"] == "Finished"


def test_a_failed_run_returns_the_claim_to_the_queue(at_once, monkeypatch):
    monkeypatch.setattr(agent, "model", failing)
    client.post("/api/claims/CLM-1001/run")
    returned = claim("CLM-1001")
    assert returned["status"] == "waiting"
    assert returned["last_run_error"] == "RuntimeError: The model is unavailable"
    assert returned["decision"] is None
    last = steps("CLM-1001")[-1]
    assert (last["kind"], last["title"]) == (
        "error",
        "Run failed, returned to the queue",
    )


def test_a_run_that_stops_without_a_decision(at_once, monkeypatch):
    monkeypatch.setattr(agent, "model", lambda: script("I'm not sure."))
    client.post("/api/claims/CLM-1001/run")
    returned = claim("CLM-1001")
    assert returned["status"] == "waiting"
    assert (
        returned["last_run_error"] == "The agent stopped without recording a decision."
    )


def test_an_unpaid_approval_is_kept_and_paid_on_the_next_try(at_once, monkeypatch):
    models = iter(
        [
            script(decision("CLM-1001", "approve", 420), "Approved."),
            script(
                decision("CLM-1001", "approve", 500),
                ("pay_claim", {"claim_id": "CLM-1001", "amount": 420}),
                "Paid.",
            ),
        ]
    )
    monkeypatch.setattr(agent, "model", lambda: next(models))
    client.post("/api/claims/CLM-1001/run")
    returned = claim("CLM-1001")
    assert returned["status"] == "waiting"
    assert returned["decision"]["payout"] == 420.0
    assert returned["payment"] is None
    assert (
        returned["last_run_error"] == "The agent approved the claim but didn't pay it."
    )
    assert "Recorded decision: approve, $420.00" in [
        s["title"] for s in steps("CLM-1001")
    ]
    client.post("/api/claims/CLM-1001/run")
    paid = claim("CLM-1001")
    assert paid["status"] == "decided"
    assert paid["decision"]["payout"] == 420.0
    assert paid["payment"]["amount"] == 420.0
    titles = [s["title"] for s in steps("CLM-1001")]
    assert "Decision refused: approve, $500.00" in titles
    assert titles.count("Paid $420.00") == 1


def test_a_failed_claim_can_run_again(at_once, monkeypatch):
    models = iter([failing(), script(*APPROVE_AND_PAY)])
    monkeypatch.setattr(agent, "model", lambda: next(models))
    client.post("/api/claims/CLM-1001/run")
    client.post("/api/claims/CLM-1001/run")
    again = claim("CLM-1001")
    assert again["status"] == "decided"
    assert again["last_run_error"] is None
    run_ids = [s["run_id"] for s in steps("CLM-1001")]
    assert len(set(run_ids)) == 2
    assert run_ids[0] != run_ids[-1]


def test_a_restart_returns_claims_left_in_progress():
    with db.connect() as conn:
        run_id = runs.start(conn, "CLM-1001", "")
        conn.execute("UPDATE claims SET failed_runs = 1 WHERE claim_id = 'CLM-1001'")
    with TestClient(app):
        pass
    returned = claim("CLM-1001")
    assert returned["status"] == "waiting"
    assert returned["last_run_error"] == "Interrupted by a restart"
    assert returned["failed_runs"] == 1
    last = steps("CLM-1001")[-1]
    assert (last["title"], last["run_id"]) == ("Interrupted by a restart", run_id)


def test_in_background_runs_in_a_thread():
    done = threading.Event()
    runs.in_background(done.set)
    assert done.wait(5)
