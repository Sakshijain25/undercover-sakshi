from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_the_manual_is_listed_by_section():
    sections = client.get("/api/documents/claims-manual/sections").json()
    assert [s["number"] for s in sections] == list(range(15))
    assert sections[0]["title"] == "UnderCover Claims Handling Manual"
    assert sections[9] == {
        "document": "claims-manual",
        "number": 9,
        "title": "Repeat claims",
    }


def test_the_wording_is_listed_by_section():
    sections = client.get("/api/documents/policy-wording/sections").json()
    assert [s["number"] for s in sections] == list(range(13))
    assert sections[3]["title"] == "Trip Delay"


def test_read_a_section():
    section = client.get("/api/documents/claims-manual/sections/10").json()
    assert section["title"] == "Meals without receipts"
    assert section["text"].startswith("## 10. Meals without receipts\n")
    assert "## 11." not in section["text"]


def test_the_text_before_the_first_section_is_section_0():
    section = client.get("/api/documents/policy-wording/sections/0").json()
    assert section["text"].startswith("# UnderCover Travel Insurance: Policy Wording")
    assert "## 1." not in section["text"]


def test_unknown_sections_and_documents():
    response = client.get("/api/documents/claims-manual/sections/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Section 99 of claims-manual not found"}
    assert client.get("/api/documents/evals/sections").status_code == 422
