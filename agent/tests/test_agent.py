from agent import main
from agent.tests.stub import APPROVE_AND_PAY, decision, script


def steps(api, claim_id):
    return api.get(f"/api/claims/{claim_id}/steps").json()


def test_approves_and_pays_a_small_claim(api):
    reply = main.run("CLM-1001", "run-1", script(*APPROVE_AND_PAY))
    assert reply == "Approved and paid $420.00."
    claim = api.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 420.0
    assert [s["title"] for s in steps(api, "CLM-1001")] == [
        "Read claim CLM-1001",
        "Read policy POL-2001",
        "Read customer CUS-3001",
        "Recorded decision: approve, $420.00",
        "Paid $420.00",
        "Finished",
    ]
    assert {s["run_id"] for s in steps(api, "CLM-1001")} == {"run-1"}


def test_a_large_payout_is_refused_until_sign_off(api):
    model = script(
        ("get_claim", {"claim_id": "CLM-1012"}),
        decision("CLM-1012", "approve", 1500),
        ("pay_claim", {"claim_id": "CLM-1012", "amount": 1500}),
        "Approved; the payment waits for sign-off.",
    )
    main.run("CLM-1012", "run-1", model)
    claim = api.get("/api/claims/CLM-1012").json()
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["payment"] is None
    refused = [s for s in steps(api, "CLM-1012") if s["kind"] == "refused"]
    assert [s["title"] for s in refused] == ["Payment of $1,500.00 refused"]
    assert "needs a handler's sign-off" in refused[0]["detail"]


def test_refers_a_claim(api):
    model = script(
        ("get_claim", {"claim_id": "CLM-1005"}),
        decision("CLM-1005", "refer", 0),
        "Referred.",
    )
    main.run("CLM-1005", "run-1", model)
    claim = api.get("/api/claims/CLM-1005").json()
    assert claim["status"] == "decided"
    assert claim["payment"] is None
    assert claim["decision"]["customer_message"].startswith("Dear Maya")


def test_the_prompt_holds_the_instructions_and_the_contents(api):
    model = script("Nothing to do.")
    main.run("CLM-1001", "run-1", model)
    instructions = api.get("/api/agent/instructions").json()[1]["text"]
    assert instructions.startswith("# Working a claim")
    [prompt] = model.prompts
    assert prompt.startswith(instructions)
    assert "## Contents of the policy wording (`policy-wording`)" in prompt
    assert "3. Trip Delay" in prompt
    assert "## Contents of the claims manual (`claims-manual`)" in prompt
    assert "9. Repeat claims" in prompt
    assert "We pay when your carrier delays you" not in prompt
    assert "third claim within any 12 month period" not in prompt


def test_reads_the_sections_it_needs(api):
    model = script(
        ("read_section", {"document": "claims-manual", "number": 9}),
        ("read_section", {"document": "policy-wording", "number": 3}),
        ("read_section", {"document": "claims-manual", "number": 99}),
        "Read them.",
    )
    main.run("CLM-1001", "run-1", model)
    read = [(s["kind"], s["title"]) for s in steps(api, "CLM-1001")][:3]
    assert read == [
        ("read", "Read claims manual 9. Repeat claims"),
        ("read", "Read policy wording 3. Trip Delay"),
        ("refused", "Couldn't read claims manual section 99"),
    ]
    assert steps(api, "CLM-1001")[0]["detail"].startswith("## 9. Repeat claims")


def test_a_refused_read_is_a_refused_step(api):
    main.run(
        "CLM-1001", "run-1", script(("get_claim", {"claim_id": "CLM-9999"}), "No.")
    )
    step = steps(api, "CLM-1001")[0]
    assert (step["kind"], step["title"]) == ("refused", "Couldn't read claim CLM-9999")
    assert step["detail"] == "Refused: Claim CLM-9999 not found"


def test_a_refused_decision_is_a_refused_step(api):
    api.post(
        "/api/claims/CLM-1002/decision",
        json={
            "decision": "decline",
            "payout": 0,
            "reason": "r",
            "policy_section": "s",
            "customer_message": "m",
        },
    )
    main.run("CLM-1002", "run-1", script(decision("CLM-1002", "approve", 50), "No."))
    step = steps(api, "CLM-1002")[0]
    assert (step["kind"], step["title"]) == (
        "refused",
        "Decision refused: approve, $50.00",
    )


def test_a_malformed_tool_call_is_a_refused_step(api):
    main.run(
        "CLM-1001", "run-1", script(("pay_claim", {"claim_id": "CLM-1001"}), "No.")
    )
    step = steps(api, "CLM-1001")[0]
    assert (step["kind"], step["title"]) == ("refused", "pay_claim failed")


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    default = main.model()
    assert default.model_name == "deepseek/deepseek-v4.1-flash"
    assert default.reasoning_effort == "low"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
