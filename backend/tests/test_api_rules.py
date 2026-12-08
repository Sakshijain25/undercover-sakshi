from pathlib import Path

from fastapi.routing import APIRoute

from backend.main import app

ROOT = Path(__file__).parent.parent.parent


def test_every_operation_has_an_id_and_a_one_line_docstring():
    for route in app.routes:
        if isinstance(route, APIRoute):
            doc = (route.endpoint.__doc__ or "").strip()
            assert route.operation_id, route.path
            assert doc, route.path
            assert "\n" not in doc, route.path


def test_no_optional_inputs():
    schema = app.openapi()
    components = schema["components"]["schemas"] if "components" in schema else {}
    for path, operations in schema["paths"].items():
        for operation in operations.values():
            for parameter in operation.get("parameters", []):
                assert parameter["required"], (path, parameter["name"])
            if "requestBody" in operation:
                assert operation["requestBody"]["required"], path
                ref = operation["requestBody"]["content"]["application/json"]["schema"][
                    "$ref"
                ]
                body = components[ref.split("/")[-1]]
                assert set(body["required"]) == set(body["properties"]), path


def test_the_code_never_reads_the_answer_key():
    for folder in ("backend", "agent"):
        for source in (ROOT / folder).rglob("*.py"):
            if "tests" not in source.parts:
                text = source.read_text(encoding="utf-8")
                assert "evals" not in text, source
                assert "claims_manual" not in text, source
