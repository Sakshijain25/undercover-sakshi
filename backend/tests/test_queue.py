from contextlib import nullcontext

import pytest
from fastapi.testclient import TestClient

from agent import main, queue_agent
from agent.tests.stub import decision, failing, script
from backend import db, queue_runs, runs
from backend.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def api(monkeypatch):
    monkeypatch.setattr(main, "backend", lambda: nullcontext(client))
    monkeypatch.setattr(main, "RETRY_DELAY", 0)
    monkeypatch.setattr(runs, "in_background", lambda target, *args: target(*args))


def use(monkeypatch, *models):
    """Give the queue agent the first model, and each claim agent the next."""
    models = iter(models)
    monkeypatch.setattr(main, "model", lambda: next(models))
    monkeypatch.setattr(queue_agent, "model", lambda: next(models))


def todo(claim_id, status):
    return {"content": f"Work {claim_id}", "claim_id": claim_id, "status": status}


def todos(*items):
    return ("write_todos", {"todos": list(items)})


def work(claim_id):
    return ("work_claim", {"claim_id": claim_id})


FINISH = ("finish_run", {"summary": "Worked the claims."})


def refer(claim_id):
    return script(decision(claim_id, "refer", 0), "Referred.")


def status(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()["status"]


def queue():
    return client.get("/api/queue").json()


def statuses():
    return [c["status"] for c in client.get("/api/claims").json()]


def told(model):
    """Return what the tools told a stub model, in order."""
    return [text for text in model.conversations[-1][2:] if text]


def test_a_run_works_up_to_its_limit(monkeypatch):
    agent = script(
        ("list_waiting_claims", {}),
        *[work(f"CLM-100{n}") for n in range(1, 5)],
        FINISH,
        "Done.",
    )
    use(monkeypatch, agent, *[refer(f"CLM-100{n}") for n in range(1, 4)])
    assert client.post("/api/queue/run", json={"limit": 3}).status_code == 202
    assert statuses().count("decided") == 3
    assert statuses().count("waiting") == 22
    assert status("CLM-1004") == "waiting"
    waiting = told(agent)[0]
    assert '"claim_id": "CLM-1001"' in waiting
    assert '"failed_runs": 0' in waiting
    assert told(agent)[1:4] == [
        f"CLM-100{n}: referred (3. Trip Delay)" for n in range(1, 4)
    ]
    assert told(agent)[4] == "Refused: This run's limit of 3 claims is reached"
    run = queue()["run"]
    assert (run["status"], run["claims_worked"], run["summary"]) == (
        "finished",
        3,
        "Worked the claims.",
    )
    assert queue()["running"] is False
    assert queue()["waiting"] == 22


def test_the_to_do_list_is_stored(monkeypatch):
    plan = [todo("CLM-1001", "to_do"), todo("CLM-1002", "to_do")]
    ticked = [
        todo("CLM-1001", "done"),
        todo("CLM-1002", "in_progress"),
        todo("CLM-1003", "to_do"),
        todo("CLM-1004", "left_for_handler"),
    ]
    seen = []

    def watch():
        seen.append(queue()["run"]["todos"])
        return refer("CLM-1001")

    agent = script(todos(*plan), work("CLM-1001"), todos(*ticked), FINISH, "Done.")
    models = iter([agent])
    monkeypatch.setattr(queue_agent, "model", lambda: next(models))
    monkeypatch.setattr(main, "model", watch)
    client.post("/api/queue/run", json={"limit": 1})
    assert seen == [plan]
    assert told(agent)[0] == "Saved your to-do list."
    assert queue()["run"]["todos"] == ticked


def test_a_failed_claim_doesnt_stop_the_run_and_is_tried_again(monkeypatch):
    agent = script(
        work("CLM-1001"),
        work("CLM-1002"),
        work("CLM-1003"),
        FINISH,
        work("CLM-1002"),
        FINISH,
        "Done.",
    )
    use(
        monkeypatch,
        agent,
        refer("CLM-1001"),
        failing(),
        refer("CLM-1003"),
        refer("CLM-1002"),
    )
    client.post("/api/queue/run", json={"limit": 3})
    assert told(agent)[1] == (
        "CLM-1002: failed (RuntimeError: The model is unavailable),"
        " back in the queue after 1 of 2 tries"
    )
    assert told(agent)[3] == (
        "Refused: These claims are still waiting and within this run's limit:"
        " CLM-1002. Work them before you finish."
    )
    assert [status(f"CLM-100{n}") for n in range(1, 4)] == ["decided"] * 3
    assert queue()["run"]["status"] == "finished"


def test_a_claim_that_fails_twice_is_left_for_a_handler(monkeypatch):
    agent = script(
        work("CLM-1001"),
        work("CLM-1001"),
        todos(todo("CLM-1001", "left_for_handler")),
        FINISH,
        "Done.",
    )
    use(monkeypatch, agent, failing(), failing())
    client.post("/api/queue/run", json={"limit": 1})
    assert told(agent)[1].endswith("left for a handler")
    assert status("CLM-1001") == "needs_handler"
    run = queue()["run"]
    assert run["status"] == "finished"
    assert run["todos"][0]["status"] == "left_for_handler"


def test_a_run_cant_finish_with_claims_missed_under_its_limit(monkeypatch):
    agent = script(
        work("CLM-1001"), work("CLM-1002"), work("CLM-1003"), FINISH, "Done."
    )
    use(monkeypatch, agent, *[refer(f"CLM-100{n}") for n in range(1, 4)])
    client.post("/api/queue/run", json={"limit": 5})
    refusal = told(agent)[3]
    assert refusal.startswith(
        "Refused: These claims are still waiting and within this run's limit:"
        " CLM-1004, CLM-1005,"
    )
    assert "CLM-1025" in refusal
    run = queue()["run"]
    assert (run["status"], run["summary"]) == ("stopped", "Stopped without a summary")


def test_each_claim_agent_starts_fresh(monkeypatch):
    agent = script(work("CLM-1001"), work("CLM-1002"), FINISH, "Done.")
    second = script(("get_claim", {"claim_id": "CLM-1002"}), "Nothing to do.")
    use(monkeypatch, agent, refer("CLM-1001"), second)
    client.post("/api/queue/run", json={"limit": 2})
    first_call = second.conversations[0]
    assert first_call[1:] == ["Please work claim CLM-1002."]
    assert not any("CLM-1001" in text for c in second.conversations for text in c)


def test_a_queue_agent_that_fails_stops_the_run(monkeypatch):
    use(monkeypatch, failing())
    client.post("/api/queue/run", json={"limit": 2})
    run = queue()["run"]
    assert (run["status"], run["summary"]) == (
        "stopped",
        "RuntimeError: The model is unavailable",
    )
    assert "in_progress" not in statuses()


def test_starting_a_run():
    assert client.post("/api/queue/run", json={"limit": 0}).status_code == 422
    with db.connect() as conn:
        queue_runs.create(conn, 5)
    response = client.post("/api/queue/run", json={"limit": 5})
    assert response.status_code == 409
    assert response.json() == {"detail": "The queue is already being worked"}
    assert queue()["running"] is True


def test_a_run_needs_waiting_claims():
    with db.connect() as conn:
        conn.execute("UPDATE claims SET status = 'decided'")
    response = client.post("/api/queue/run", json={"limit": 5})
    assert response.status_code == 409
    assert response.json() == {"detail": "No claims are waiting"}
    assert queue() == {"running": False, "waiting": 0, "run": None}


def test_an_ended_run_takes_no_more_work():
    with db.connect() as conn:
        queue_run_id = queue_runs.create(conn, 5)
    path = f"/api/queue/runs/{queue_run_id}"
    assert client.post(f"{path}/end", json={"error": ""}).status_code == 200
    assert client.put(f"{path}/todos", json={"todos": []}).status_code == 409
    response = client.post(
        "/api/claims/CLM-1001/runs", json={"queue_run_id": queue_run_id}
    )
    assert response.json() == {"detail": f"Queue run {queue_run_id} has ended"}
    assert (
        client.post("/api/queue/runs/nope/end", json={"error": ""}).status_code == 404
    )
    assert (
        client.put("/api/queue/runs/nope/todos", json={"todos": []}).status_code == 404
    )


def test_a_restart_stops_a_run_that_was_going():
    with db.connect() as conn:
        queue_runs.create(conn, 5)
    with TestClient(app):
        pass
    run = queue()["run"]
    assert (run["status"], run["summary"]) == ("stopped", "Interrupted by a restart")


def test_both_sets_of_instructions():
    sets = client.get("/api/agent/instructions").json()
    assert [(s["name"], s["title"]) for s in sets] == [
        ("queue", "Running the queue"),
        ("claim", "Working a claim"),
    ]
    assert all("evals" not in s["text"] for s in sets)
