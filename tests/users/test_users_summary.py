from uuid import uuid4

from fastapi.testclient import TestClient

from recon.main import app


def test_summary_counts_users_by_domain():
    domain = f"team-{uuid4().hex[:8]}.com"
    with TestClient(app) as client:
        before = client.get("/api/users/summary").json()
        client.post("/api/users/", json={"name": "Ana", "email": f"ana@{domain}"})
        client.post("/api/users/", json={"name": "Ben", "email": f"ben@{domain}"})
        after = client.get("/api/users/summary")
        assert after.status_code == 200
        assert after.json()["total_users"] == before["total_users"] + 2
        assert after.json()["by_domain"][domain] == 2


def test_summary_is_not_read_as_a_user_id():
    with TestClient(app) as client:
        assert client.get("/api/users/summary").status_code == 200
