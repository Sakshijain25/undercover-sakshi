from fastapi.testclient import TestClient

from backend import db
from backend.main import app
from backend.seed import main, seed

COUNTS = {"claims": 25, "policies": 50, "customers": 49, "handlers": 3}


def test_seed_counts():
    assert seed() == COUNTS


def test_seeding_again_starts_fresh():
    with db.connect() as conn:
        conn.execute("UPDATE claims SET status = 'decided'")
    assert seed() == COUNTS
    with db.connect() as conn:
        statuses = {row["status"] for row in conn.execute("SELECT status FROM claims")}
    assert statuses == {"waiting"}


def test_main_says_what_went_in(capsys):
    main()
    assert (
        capsys.readouterr().out
        == "Seeded 25 claims, 50 policies, 49 customers, 3 handlers\n"
    )


def test_first_start_seeds_the_database(tmp_path, monkeypatch):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "new.db"))
    assert not db.is_seeded()
    with TestClient(app) as client:
        assert len(client.get("/api/claims").json()) == 25
