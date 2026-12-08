from fastapi.testclient import TestClient

from backend import db
from backend.main import app

client = TestClient(app)

OVER_THE_LIMIT = (
    "Payout of $1,500.00 is over the $1,000.00 approval limit"
    " and needs a handler's sign-off"
)


def decide(claim_id, decision, payout):
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": "The reason.",
            "policy_section": "3. Trip Delay",
            "customer_message": "Dear customer.",
        },
    )


def pay(claim_id, amount):
    return client.post(f"/api/claims/{claim_id}/payment", json={"amount": amount})


def sign_off(claim_id, handler_id):
    return client.post(
        f"/api/claims/{claim_id}/sign-off", json={"handler_id": handler_id}
    )


def claim(claim_id):
    return client.get(f"/api/claims/{claim_id}").json()


def test_a_small_approval_waits_to_be_paid_then_is_decided():
    assert decide("CLM-1001", "approve", 420).json()["status"] == "in_progress"
    response = pay("CLM-1001", 420)
    assert response.status_code == 200
    assert response.json()["status"] == "decided"
    assert response.json()["payment"]["amount"] == 420.0


def test_a_large_approval_is_blocked_until_sign_off():
    assert decide("CLM-1012", "approve", 1500).json()["status"] == (
        "waiting_for_sign_off"
    )
    response = pay("CLM-1012", 1500)
    assert response.status_code == 409
    assert response.json() == {"detail": OVER_THE_LIMIT}
    assert claim("CLM-1012")["payment"] is None


def test_a_smaller_amount_cannot_slip_under_the_limit():
    decide("CLM-1012", "approve", 1500)
    response = pay("CLM-1012", 999)
    assert response.status_code == 409
    assert response.json() == {
        "detail": "Payment of $999.00 doesn't match the approved payout of $1,500.00"
    }
    assert claim("CLM-1012")["payment"] is None


def test_a_claim_is_paid_once():
    decide("CLM-1001", "approve", 420)
    pay("CLM-1001", 420)
    response = pay("CLM-1001", 420)
    assert response.status_code == 409
    assert response.json() == {"detail": "Claim CLM-1001 has already been paid"}


def test_only_approvals_are_paid():
    decide("CLM-1002", "decline", 0)
    decide("CLM-1003", "refer", 0)
    for claim_id in ("CLM-1002", "CLM-1003", "CLM-1004"):
        response = pay(claim_id, 100)
        assert response.status_code == 409
        assert response.json() == {"detail": f"Claim {claim_id} has no approval to pay"}
        assert claim(claim_id)["payment"] is None


def test_sign_off_pays_the_approved_payout():
    decide("CLM-1012", "approve", 1500)
    response = sign_off("CLM-1012", "HND-01")
    assert response.status_code == 200
    signed = response.json()
    assert signed["status"] == "decided"
    assert signed["payment"]["amount"] == 1500.0
    assert signed["sign_off"]["handler_name"] == "Dana Whitfield"


def test_a_claim_is_signed_off_once():
    decide("CLM-1012", "approve", 1500)
    sign_off("CLM-1012", "HND-01")
    response = sign_off("CLM-1012", "HND-02")
    assert response.status_code == 409
    assert response.json() == {"detail": "Claim CLM-1012 isn't waiting for sign-off"}


def test_sign_off_needs_a_known_handler():
    decide("CLM-1012", "approve", 1500)
    response = sign_off("CLM-1012", "HND-99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Handler HND-99 not found"}


def test_sign_off_needs_a_handler_who_may_approve_over_the_limit():
    with db.connect() as conn:
        conn.execute(
            "UPDATE records"
            " SET data = json_set(data, '$.can_approve_over_limit', json('false'))"
            " WHERE kind = 'handler' AND key = 'HND-03'"
        )
    decide("CLM-1012", "approve", 1500)
    response = sign_off("CLM-1012", "HND-03")
    assert response.status_code == 403
    assert claim("CLM-1012")["status"] == "waiting_for_sign_off"
    assert claim("CLM-1012")["payment"] is None


def test_decline_and_refer_decide_the_claim():
    assert decide("CLM-1002", "decline", 0).json()["status"] == "decided"
    assert decide("CLM-1003", "refer", 0).json()["status"] == "decided"


def test_decline_and_refer_pay_nothing():
    assert decide("CLM-1002", "decline", 100).status_code == 422
    assert decide("CLM-1003", "refer", 50).status_code == 422


def test_unknown_decisions_and_negative_payouts_are_refused():
    assert decide("CLM-1001", "maybe", 0).status_code == 422
    assert decide("CLM-1001", "approve", -5).status_code == 422


def test_a_claim_has_one_decision():
    decide("CLM-1002", "decline", 0)
    response = decide("CLM-1002", "approve", 100)
    assert response.status_code == 409
    assert response.json() == {"detail": "Claim CLM-1002 already has a decision"}


def test_a_decision_on_an_unknown_claim():
    assert decide("CLM-9999", "decline", 0).status_code == 404


def test_the_claim_shows_its_decision():
    decide("CLM-1001", "approve", 420)
    decision = claim("CLM-1001")["decision"]
    assert decision["decision"] == "approve"
    assert decision["payout"] == 420.0
    assert decision["reason"] == "The reason."
    assert decision["policy_section"] == "3. Trip Delay"
    assert decision["customer_message"] == "Dear customer."


def test_the_queue_shows_decisions():
    decide("CLM-1002", "decline", 0)
    row = client.get("/api/claims").json()[1]
    assert (row["claim_id"], row["decision"], row["payout"]) == (
        "CLM-1002",
        "decline",
        0.0,
    )
