from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from recon.db import Base, get_session
from recon.main import app


@pytest.fixture
def client() -> Generator[TestClient]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine)

    def override_get_session() -> Generator[Session]:
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_template_full_crud_and_stats(client: TestClient) -> None:
    create_res = client.post(
        "/api/outreach/",
        json={
            "name": "Intro Followup",
            "subject": "Hello {first_name}",
            "body": "Hi {first_name} from {company_name}, best {sender_name}",
        },
    )
    assert create_res.status_code == 201
    template_id = create_res.json()["id"]

    get_res = client.get(f"/api/outreach/{template_id}")
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Intro Followup"

    patch_res = client.patch(
        f"/api/outreach/{template_id}",
        json={"subject": "Updated subject for {company_name}"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["subject"] == "Updated subject for {company_name}"

    bad_patch = client.patch(
        f"/api/outreach/{template_id}",
        json={"body": "Hi {invalid_var}"},
    )
    assert bad_patch.status_code == 422

    stats_res = client.get("/api/outreach/stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_templates"] >= 1
    assert any(
        item["template_id"] == template_id for item in stats["drafts_by_template"]
    )

    del_res = client.delete(f"/api/outreach/{template_id}")
    assert del_res.status_code == 204

    missing_res = client.get(f"/api/outreach/{template_id}")
    assert missing_res.status_code == 404


def test_coverage_and_draft_filters(client):
    def create(path, payload):
        response = client.post(path, json=payload)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    stats = client.get("/api/outreach/stats").json()
    assert stats["coverage_percentage"] == 0.0

    def add_company(name):
        return create(
            "/api/companies/",
            {
                "name": name,
                "industry": "Fintech",
                "country": "Spain",
                "size_range": "11-50",
            },
        )

    company_a = add_company("Coverage A")
    company_b = add_company("Coverage B")

    def add_contact(company_id, name, email):
        return create(
            "/api/contacts/",
            {
                "company_id": company_id,
                "first_name": name,
                "last_name": "Test",
                "job_title": "CEO",
                "email": email,
            },
        )

    contact_a = add_contact(company_a, "Alice", "alice@example.com")
    contact_b = add_contact(company_b, "Bob", "bob@example.com")

    add_contact(company_a, "NoEmail", None)

    opted_out = add_contact(company_a, "OptOut", "optout@example.com")

    response = client.patch(f"/api/contacts/{opted_out}/opt-out")
    assert response.status_code == 200

    template = create(
        "/api/outreach/",
        {
            "name": "Coverage test",
            "subject": "Hello {first_name}",
            "body": "Hello from {sender_name}",
        },
    )

    for _ in range(2):
        create(
            "/api/outreach/drafts",
            {
                "contact_id": contact_a,
                "template_id": template,
                "sender_name": "Test",
            },
        )

    stats = client.get("/api/outreach/stats").json()

    assert stats["eligible_contacts"] == 2
    assert stats["contacts_with_drafts"] == 1
    assert stats["total_drafts"] == 2
    assert stats["coverage_percentage"] == 50.0

    counts = {
        row["company_id"]: row["draft_count"] for row in stats["drafts_by_company"]
    }

    assert counts[company_a] == 2
    # Companies without drafts are left out, so the list stays short.
    assert company_b not in counts

    for query, expected in [
        (f"contact_id={contact_a}", 2),
        (f"contact_id={contact_b}", 0),
        (f"company_id={company_a}", 2),
        (f"company_id={company_b}", 0),
        (f"contact_id={contact_a}&company_id={company_b}", 0),
    ]:
        response = client.get("/api/outreach/drafts?" + query)
        assert response.status_code == 200
        assert len(response.json()) == expected

    assert client.get("/api/outreach/drafts?contact_id=0").status_code == 422
