from fastapi.testclient import TestClient

from backend.main import app
from backend.seed import load

client = TestClient(app)


def test_list_claims():
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert {c["status"] for c in claims} == {"waiting"}
    assert claims[0] == {
        "claim_id": "CLM-1001",
        "customer_name": "Maya Patel",
        "claim_type": "trip_delay",
        "summary": "Flight home canceled by the airline, rebooked the next morning",
        "amount_claimed": 420.0,
        "submitted_on": "2026-06-24",
        "status": "waiting",
        "decision": None,
        "payout": None,
        "last_run_error": None,
        "failed_runs": 0,
    }


def test_get_claim():
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["customer_name"] == "Maya Patel"
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["status"] == "waiting"
    assert claim["decision"] is None
    assert claim["payment"] is None
    assert claim["sign_off"] is None


def test_unknown_claim():
    response = client.get("/api/claims/CLM-9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Claim CLM-9999 not found"}


def test_get_policy():
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"]["plan"] == "premium"
    assert policy["plan"]["trip_delay_max"] == 800.0
    assert policy["plan"]["deductible"] == 50.0
    assert policy["plan"]["deductible_applies_to"] == ["baggage", "emergency_medical"]
    assert policy["add_ons"] == []


def test_policy_add_ons_come_in_full():
    with_add_on = next(
        p for p in load("policies.json") if "electronics_plus" in p["add_ons"]
    )
    policy = client.get(f"/api/policies/{with_add_on['policy_id']}").json()
    electronics = next(
        a for a in policy["add_ons"] if a["add_on"] == "electronics_plus"
    )
    assert electronics["name"] == "Electronics Plus"
    assert electronics["electronics_per_item_limit"] == 1200.0


def test_unknown_policy():
    response = client.get("/api/policies/POL-9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Policy POL-9999 not found"}


def test_get_customer():
    customer = client.get("/api/customers/CUS-3001").json()
    assert customer["name"] == "Maya Patel"
    assert [c["claim_id"] for c in customer["previous_claims"]] == ["CLM-0412"]


def test_unknown_customer():
    assert client.get("/api/customers/CUS-9999").status_code == 404


def test_list_handlers():
    handlers = client.get("/api/handlers").json()
    assert [h["name"] for h in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
        "Priya Raman",
    ]


def test_policy_wording():
    text = client.get("/api/policy-wording").json()["text"]
    assert text.startswith("# UnderCover Travel Insurance: Policy Wording")
