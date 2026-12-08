from contextlib import nullcontext

import pytest
from fastapi.testclient import TestClient

from agent import main
from backend.main import app
from backend.seed import seed


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    """Give every test a freshly seeded database of its own."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "test.db"))
    seed()


@pytest.fixture
def api(monkeypatch):
    """Send the agent's calls straight to the backend app."""
    client = TestClient(app)
    monkeypatch.setattr(main, "backend", lambda: nullcontext(client))
    return client
