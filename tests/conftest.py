"""Shared fixtures for the tests that cross several modules (the map and the
campaigns). Folders with their own conftest.py or fixtures keep using theirs."""

import os

# The tests use their own databases: the warm-up would read the real one.
os.environ["RECON_WARM_UP"] = "no"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from recon.cache import forget
from recon.db import Base, get_session
from recon.main import app

MADRID = {
    "country_code": "ESP",
    "country": "Spain",
    "region_code": "ESP-MAD",
    "region": "Madrid",
    "city": "Madrid",
    "latitude": 40.42,
    "longitude": -3.69,
}
GETAFE = MADRID | {"city": "Getafe", "latitude": 40.3, "longitude": -3.73}
CORDOBA = {
    "country_code": "ARG",
    "country": "Argentina",
    "region_code": "ARG-COR",
    "region": "Córdoba",
    "city": "Córdoba",
    "latitude": -31.41,
    "longitude": -64.18,
}


@pytest.fixture(autouse=True)
def empty_cache():
    """Each test starts without answers kept from another test's database."""
    forget()


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()


@pytest.fixture
def world(client):
    """Acme in Madrid (two people, one opted out), Bolt in Getafe (one person
    without email), Cima in Córdoba (one person) and Dune, not on the map."""
    companies = [
        ("Acme", "Software", "Spain", "11-50", MADRID),
        ("Bolt", "Energy", "Spain", "51-200", GETAFE),
        ("Cima", "Software", "Argentina", "1-10", CORDOBA),
        ("Dune", "Retail", "France", "1-10", None),
    ]
    for number, (name, industry, country, size, place) in enumerate(companies, 1):
        company = {
            "name": name,
            "industry": industry,
            "country": country,
            "size_range": size,
        }
        assert client.post("/api/companies/", json=company).status_code == 201
        if place:
            path = f"/api/territory/companies/{number}/location"
            assert client.put(path, json=place).status_code == 200
    people = [
        (1, "Ana", "CEO", "ana@acme.example.com"),
        (1, "Luis", "CFO", "luis@acme.example.com"),
        (2, "Marta", "Chief of Sales", None),
        (3, "Nina", "Head of Sales", "nina@cima.example.com"),
    ]
    for company_id, name, title, email in people:
        contact = {
            "company_id": company_id,
            "first_name": name,
            "last_name": "Ruiz",
            "email": email,
            "job_title": title,
        }
        assert client.post("/api/contacts/", json=contact).status_code == 201
    assert client.patch("/api/contacts/2/opt-out").status_code == 200
    return client
