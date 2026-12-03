from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from recon.db import Base, get_session
from recon.outreach.api import router

# A fresh in-memory database just for these tests, so we never touch recon.db.
engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)


def override_get_session():
    with Session(engine) as session:
        yield session


# A tiny app with only the outreach router, so the tests work
# even before the router is registered in main.py.
app = FastAPI()
app.include_router(router)
app.dependency_overrides[get_session] = override_get_session
client = TestClient(app)

GOOD = {
    "name": "First contact",
    "subject": "Idea for {company_name}",
    "body": "Hi {first_name},",
}


def setup_function():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def test_create_and_list_template():
    response = client.post("/api/outreach/", json=GOOD)
    assert response.status_code == 201
    assert response.json()["id"] == 1

    response = client.get("/api/outreach/")
    assert response.status_code == 200
    assert [t["name"] for t in response.json()] == ["First contact"]


def test_unknown_placeholder_rejected():
    response = client.post("/api/outreach/", json={**GOOD, "body": "Hi {nickname}"})
    assert response.status_code == 422


def test_duplicate_name_rejected():
    client.post("/api/outreach/", json=GOOD)
    response = client.post("/api/outreach/", json=GOOD)
    assert response.status_code == 409


def test_empty_fields_rejected():
    response = client.post(
        "/api/outreach/", json={"name": "", "subject": "x", "body": "y"}
    )
    assert response.status_code == 422
