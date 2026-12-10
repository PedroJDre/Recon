import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from recon.db import Base, get_session
from recon.pipeline.api import router as pipeline_router

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)


def override_get_session():
    with Session(engine) as session:
        yield session


app = FastAPI()
app.include_router(pipeline_router)
app.dependency_overrides[get_session] = override_get_session

DEAL = {"contact_id": 1, "stage": "new", "deal_value": "2500.00"}


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def create(client):
    response = client.post("/api/pipeline/", json=DEAL)
    assert response.status_code == 201
    return response.json()


def test_create_and_list(client):
    entry = create(client)
    assert entry["deal_value"] == "2500.00"
    assert client.get("/api/pipeline/").json() == [entry]


def test_get_entry(client):
    entry = create(client)
    response = client.get(f"/api/pipeline/{entry['id']}")
    assert response.status_code == 200
    assert response.json() == entry


def test_update_changes_only_what_is_sent(client):
    entry = create(client)
    response = client.patch(f"/api/pipeline/{entry['id']}", json={"stage": "replied"})
    assert response.status_code == 200
    assert response.json()["stage"] == "replied"
    assert response.json()["deal_value"] == "2500.00"


def test_delete_entry(client):
    entry = create(client)
    assert client.delete(f"/api/pipeline/{entry['id']}").status_code == 204
    assert client.get(f"/api/pipeline/{entry['id']}").status_code == 404


def test_missing_entry_returns_404(client):
    assert client.get("/api/pipeline/99").status_code == 404
    assert client.patch("/api/pipeline/99", json={"stage": "new"}).status_code == 404
    assert client.delete("/api/pipeline/99").status_code == 404


def test_invalid_stage_or_value_returns_422(client):
    bad_stage = {**DEAL, "stage": "won"}
    negative = {**DEAL, "deal_value": "-1"}
    assert client.post("/api/pipeline/", json=bad_stage).status_code == 422
    assert client.post("/api/pipeline/", json=negative).status_code == 422
