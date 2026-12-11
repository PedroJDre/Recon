from uuid import uuid4

from fastapi.testclient import TestClient

from recon.main import app


def new_user():
    return {"name": "Ana", "email": f"ana-{uuid4().hex[:8]}@example.com"}


def test_create_and_get_user():
    with TestClient(app) as client:
        created = client.post("/api/users/", json=new_user())
        assert created.status_code == 201
        user_id = created.json()["id"]
        found = client.get(f"/api/users/{user_id}")
        assert found.status_code == 200
        assert found.json()["name"] == "Ana"


def test_duplicate_email_returns_409():
    with TestClient(app) as client:
        user = new_user()
        client.post("/api/users/", json=user)
        assert client.post("/api/users/", json=user).status_code == 409


def test_update_user():
    with TestClient(app) as client:
        user_id = client.post("/api/users/", json=new_user()).json()["id"]
        changed = new_user()
        changed["name"] = "Ana Lopez"
        updated = client.put(f"/api/users/{user_id}", json=changed)
        assert updated.status_code == 200
        assert updated.json()["name"] == "Ana Lopez"


def test_delete_user():
    with TestClient(app) as client:
        user_id = client.post("/api/users/", json=new_user()).json()["id"]
        assert client.delete(f"/api/users/{user_id}").status_code == 204
        assert client.get(f"/api/users/{user_id}").status_code == 404


def test_missing_user_returns_404():
    with TestClient(app) as client:
        assert client.get("/api/users/999999").status_code == 404
        assert client.put("/api/users/999999", json=new_user()).status_code == 404
        assert client.delete("/api/users/999999").status_code == 404
