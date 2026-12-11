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
