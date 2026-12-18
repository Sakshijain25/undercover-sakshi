from contextlib import nullcontext

import pytest
from fastapi.testclient import TestClient

from agent import main as agent
from agent.tests.stub import (
    APPROVE_AND_PAY,
    decision,
    failing,
    flaky,
    looping,
    script,
)
from backend import db, queue_runs, runs
from backend.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def api(monkeypatch):
    monkeypatch.setattr(agent, "backend", lambda: nullcontext(client))
    monkeypatch.setattr(agent, "RETRY_DELAY", 0)


def claim(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()


def start(claim_id, queue_run_id=""):
    return client.post(
        f"/api/claims/{claim_id}/runs", json={"queue_run_id": queue_run_id}
    )


def work(claim_id, model, monkeypatch):
    monkeypatch.setattr(agent, "model", lambda: model)
    return agent.work(claim_id, start(claim_id).json()["run_id"])


def test_a_failed_claim_goes_back_in_the_queue(monkeypatch):
    outcome = work("CLM-1003", failing(), monkeypatch)
    assert outcome == (
        "CLM-1003: failed (RuntimeError: The model is unavailable),"
        " back in the queue after 1 of 2 tries"
    )
    returned = claim("CLM-1003")
    assert (returned["status"], returned["failed_runs"]) == ("waiting", 1)


def test_a_claim_that_fails_twice_is_left_for_a_handler(monkeypatch):
    work("CLM-1003", failing(), monkeypatch)
    outcome = work("CLM-1003", failing(), monkeypatch)
    assert outcome == (
        "CLM-1003: failed (RuntimeError: The model is unavailable), left for a handler"
    )
    left = claim("CLM-1003")
    assert (left["status"], left["failed_runs"]) == ("needs_handler", 2)
    last = client.get("/api/claims/CLM-1003/steps").json()[-1]
    assert (last["kind"], last["title"]) == ("error", "Run failed, left for a handler")


def test_a_handler_can_run_a_claim_left_for_them(monkeypatch):
    with db.connect() as conn:
        conn.execute("UPDATE claims SET status = 'needs_handler', failed_runs = 2")
        conn.execute("UPDATE claims SET status = 'waiting' WHERE claim_id = 'CLM-1002'")
        queue_run_id = queue_runs.create(conn, 5)
    assert start("CLM-1001", queue_run_id).status_code == 409
    outcome = work("CLM-1001", script(*APPROVE_AND_PAY), monkeypatch)
    assert outcome == "CLM-1001: approved, paid $420.00"


def test_the_outcome_of_each_decision(monkeypatch):
    big = script(
        decision("CLM-1012", "approve", 1500),
        ("pay_claim", {"claim_id": "CLM-1012", "amount": 1500}),
        "Waits for sign-off.",
    )
    assert work("CLM-1012", big, monkeypatch) == (
        "CLM-1012: approved $1,500.00, waiting for a handler's sign-off"
    )
    refer = script(decision("CLM-1005", "refer", 0), "Referred.")
    assert work("CLM-1005", refer, monkeypatch) == "CLM-1005: referred (3. Trip Delay)"
    decline = script(decision("CLM-1006", "decline", 0), "Declined.")
    assert work("CLM-1006", decline, monkeypatch) == (
        "CLM-1006: declined (3. Trip Delay)"
    )


def test_a_timeout_from_the_model_is_retried(monkeypatch):
    outcome = work("CLM-1001", flaky(2, *APPROVE_AND_PAY), monkeypatch)
    assert outcome == "CLM-1001: approved, paid $420.00"
    assert claim("CLM-1001")["failed_runs"] == 0


def test_a_model_that_keeps_timing_out_fails_the_run(monkeypatch):
    outcome = work("CLM-1001", flaky(3, *APPROVE_AND_PAY), monkeypatch)
    assert "failed (APITimeoutError" in outcome
    assert claim("CLM-1001")["failed_runs"] == 1


def test_a_model_stuck_in_a_loop_is_stopped(monkeypatch):
    model = looping(30)
    outcome = work("CLM-1001", model, monkeypatch)
    assert "failed (ModelCallLimitExceededError" in outcome
    assert len(model.prompts) == agent.CLAIM_MODEL_CALLS


def test_only_a_waiting_claim_starts(monkeypatch):
    work("CLM-1005", script(decision("CLM-1005", "refer", 0), "Referred."), monkeypatch)
    response = start("CLM-1005")
    assert response.status_code == 409
    assert response.json() == {"detail": "Claim CLM-1005 isn't waiting"}
    assert start("CLM-9999").status_code == 404


def test_only_the_current_run_can_end():
    first = start("CLM-1001").json()["run_id"]
    with db.connect() as conn:
        runs.end(conn, "CLM-1001", first, "boom")
    start("CLM-1001")
    response = client.post(f"/api/claims/CLM-1001/runs/{first}/end", json={"error": ""})
    assert response.status_code == 409
    assert claim("CLM-1001")["status"] == "in_progress"


def test_start_and_end_through_the_api():
    run_id = start("CLM-1001").json()["run_id"]
    assert claim("CLM-1001")["status"] == "in_progress"
    response = client.post(
        f"/api/claims/CLM-1001/runs/{run_id}/end", json={"error": "boom"}
    )
    assert response.json() == {
        "outcome": "CLM-1001: failed (boom), back in the queue after 1 of 2 tries"
    }
