MOCK = {"name": "Mock data", "kind": "mock"}


def test_create_and_list_sources(client):
    response = client.post("/api/sourcing/", json=MOCK)
    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "Mock data",
        "kind": "mock",
        "is_active": True,
    }

    response = client.get("/api/sourcing/")
    assert response.status_code == 200
    assert [source["name"] for source in response.json()] == ["Mock data"]


def test_duplicate_name_is_rejected(client):
    client.post("/api/sourcing/", json=MOCK)
    response = client.post("/api/sourcing/", json=MOCK)
    assert response.status_code == 409


def test_empty_name_is_rejected(client):
    response = client.post("/api/sourcing/", json={"name": "", "kind": "mock"})
    assert response.status_code == 422


def test_get_one_source(client):
    client.post("/api/sourcing/", json=MOCK)
    assert client.get("/api/sourcing/1").json()["name"] == "Mock data"
    assert client.get("/api/sourcing/99").status_code == 404


def test_update_source(client):
    client.post("/api/sourcing/", json=MOCK)
    changes = {"name": "Mock data", "kind": "mock", "is_active": False}
    response = client.put("/api/sourcing/1", json=changes)
    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_update_to_a_taken_name_is_rejected(client):
    client.post("/api/sourcing/", json=MOCK)
    client.post("/api/sourcing/", json={"name": "Other", "kind": "mock"})
    response = client.put("/api/sourcing/2", json=MOCK)
    assert response.status_code == 409


def test_delete_source(client):
    client.post("/api/sourcing/", json=MOCK)
    assert client.delete("/api/sourcing/1").status_code == 204
    assert client.get("/api/sourcing/1").status_code == 404
    assert client.delete("/api/sourcing/1").status_code == 404
