import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from recon.companies.api import router as companies_router
from recon.contacts.api import router as contacts_router
from recon.db import Base, get_session
from recon.outreach.api import router as outreach_router
from recon.outreach.service import TemplateError, find_placeholders, render_text

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)


def override_get_session():
    with Session(engine) as session:
        yield session


app = FastAPI()
app.include_router(companies_router)
app.include_router(contacts_router)
app.include_router(outreach_router)
app.dependency_overrides[get_session] = override_get_session
client = TestClient(app)

GOOD = {
    "name": "First contact",
    "subject": "Idea for {company_name}",
    "body": "Hi {first_name}, best from {sender_name}.",
}


def setup_function():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


# --- Unit tests for service logic ---


def test_find_placeholders_extracts_names():
    assert find_placeholders("Hi {first_name} at {company_name}") == {
        "first_name",
        "company_name",
    }


def test_find_placeholders_broken_braces():
    with pytest.raises(TemplateError):
        find_placeholders("Hi {first_name")


def test_render_text_replaces_placeholders():
    result = render_text(
        "Hello {first_name} from {company_name}",
        {"first_name": "Ada", "company_name": "Acme"},
    )
    assert result == "Hello Ada from Acme"


# --- Endpoint tests for templates ---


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


def test_broken_braces_rejected():
    response = client.post("/api/outreach/", json={**GOOD, "body": "Hi {first_name"})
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


# --- Endpoint tests for drafts ---


def test_create_and_list_draft():
    company_res = client.post(
        "/api/companies/",
        json={
            "name": "Acme Corp",
            "country": "Spain",
            "industry": "Software",
            "size_range": "51-200",
        },
    )
    assert company_res.status_code == 201
    company_id = company_res.json()["id"]


    contact_res = client.post(
        "/api/contacts/",
        json={
            "first_name": "Ada",
            "last_name": "Lovelace",
            "email": "ada@example.com",
            "job_title": "CTO",
            "company_id": company_id,
        },
    )


   assert contact_res.status_code == 201
    contact_id = contact_res.json()["id"]

    tmpl_res = client.post("/api/outreach/", json=GOOD)
    template_id = tmpl_res.json()["id"]

    draft_res = client.post(
        "/api/outreach/drafts",
        json={
            "template_id": template_id,
            "contact_id": contact_id,
            "sender_name": "Lucrezia",
        },
    )
    assert draft_res.status_code == 201
    data = draft_res.json()
    assert data["subject"] == "Idea for Acme Corp"
    assert data["body"] == "Hi Ada, best from Lucrezia."

    list_res = client.get("/api/outreach/drafts")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1


def test_draft_missing_template_returns_404():
    response = client.post(
        "/api/outreach/drafts",
        json={"template_id": 999, "contact_id": 1, "sender_name": "Lucrezia"},
    )
    assert response.status_code == 404


def test_draft_missing_contact_returns_404():
    tmpl_res = client.post("/api/outreach/", json=GOOD)
    template_id = tmpl_res.json()["id"]

    response = client.post(
        "/api/outreach/drafts",
        json={
            "template_id": template_id,
            "contact_id": 999,
            "sender_name": "Lucrezia",
        },
    )
    assert response.status_code == 404
