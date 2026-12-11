from uuid import uuid4

from fastapi.testclient import TestClient

from recon.main import app


def new_rule():
    return {"field": "industry", "value": f"fintech-{uuid4().hex[:8]}", "points": 30}


def test_create_and_get_rule():
    with TestClient(app) as client:
        created = client.post("/api/enrichment/", json=new_rule())
        assert created.status_code == 201
        rule_id = created.json()["id"]
        found = client.get(f"/api/enrichment/{rule_id}")
        assert found.status_code == 200
        assert found.json()["points"] == 30


def test_duplicate_rule_returns_409():
    with TestClient(app) as client:
        rule = new_rule()
        client.post("/api/enrichment/", json=rule)
        again = client.post("/api/enrichment/", json=rule)
        assert again.status_code == 409


def test_update_rule():
    with TestClient(app) as client:
        rule_id = client.post("/api/enrichment/", json=new_rule()).json()["id"]
        changed = new_rule()
        changed["points"] = 50
        updated = client.put(f"/api/enrichment/{rule_id}", json=changed)
        assert updated.status_code == 200
        assert updated.json()["points"] == 50


def test_delete_rule():
    with TestClient(app) as client:
        rule_id = client.post("/api/enrichment/", json=new_rule()).json()["id"]
        deleted = client.delete(f"/api/enrichment/{rule_id}")
        assert deleted.status_code == 204
        gone = client.get(f"/api/enrichment/{rule_id}")
        assert gone.status_code == 404


def test_missing_rule_returns_404():
    with TestClient(app) as client:
        assert client.get("/api/enrichment/999999").status_code == 404
        assert client.put("/api/enrichment/999999", json=new_rule()).status_code == 404
        assert client.delete("/api/enrichment/999999").status_code == 404


def test_points_above_100_returns_422():
    with TestClient(app) as client:
        rule = new_rule()
        rule["points"] = 150
        assert client.post("/api/enrichment/", json=rule).status_code == 422
