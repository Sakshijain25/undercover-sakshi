from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def step(claim_id, title, kind="action"):
    return client.post(
        f"/api/claims/{claim_id}/steps",
        json={"run_id": "run-1", "kind": kind, "title": title, "detail": "..."},
    )


def test_steps_come_back_in_order():
    for title in ("Read claim CLM-1001", "Read policy POL-2001", "Paid $420.00"):
        assert step("CLM-1001", title).status_code == 200
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [s["title"] for s in steps] == [
        "Read claim CLM-1001",
        "Read policy POL-2001",
        "Paid $420.00",
    ]
    assert steps[0]["run_id"] == "run-1"
    assert steps[0]["kind"] == "action"


def test_steps_belong_to_their_claim():
    step("CLM-1001", "Read claim CLM-1001")
    assert client.get("/api/claims/CLM-1002/steps").json() == []


def test_steps_need_a_known_claim_and_kind():
    assert step("CLM-9999", "Read claim").status_code == 404
    assert client.get("/api/claims/CLM-9999/steps").status_code == 404
    assert step("CLM-1001", "Read claim", kind="guess").status_code == 422
