import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from recon.companies.api import router as companies_router
from recon.contacts.api import router as contacts_router
from recon.contacts.models import ContactRow
from recon.db import Base, get_session
from recon.pipeline.api import router as pipeline_router
from recon.pipeline.models import StageChangeRow

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)


def override_get_session():
    with Session(engine) as session:
        yield session


app = FastAPI()
app.include_router(companies_router)
app.include_router(contacts_router)
app.include_router(pipeline_router)
app.dependency_overrides[get_session] = override_get_session

COMPANY = {
    "name": "Acme",
    "website": None,
    "industry": "Software",
    "country": "Spain",
    "size_range": "11-50",
}
CONTACT = {
    "company_id": 1,
    "first_name": "Ana",
    "last_name": "Ruiz",
    "email": "ana@example.com",
    "job_title": "CFO",
}
DEAL = {"contact_id": 1, "stage": "new", "deal_value": "2500.00"}


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    client = TestClient(app)
    assert client.post("/api/companies/", json=COMPANY).status_code == 201
    assert client.post("/api/contacts/", json=CONTACT).status_code == 201
    return client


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


def test_unknown_contact_returns_404(client):
    response = client.post("/api/pipeline/", json={**DEAL, "contact_id": 99})
    assert response.status_code == 404


def test_deleting_contact_deletes_its_deals(client):
    entry = create(client)
    with Session(engine) as session:
        session.delete(session.get(ContactRow, 1))
        session.commit()
    assert client.get(f"/api/pipeline/{entry['id']}").status_code == 404


def history(client, entry_id):
    response = client.get(f"/api/pipeline/{entry_id}/history")
    assert response.status_code == 200
    return [(c["from_stage"], c["to_stage"]) for c in response.json()]


def test_creating_an_entry_records_its_first_stage(client):
    entry = create(client)
    assert history(client, entry["id"]) == [(None, "new")]


def test_changing_the_stage_is_recorded_in_order(client):
    entry = create(client)
    client.patch(f"/api/pipeline/{entry['id']}", json={"stage": "contacted"})
    client.patch(f"/api/pipeline/{entry['id']}", json={"stage": "replied"})
    assert history(client, entry["id"]) == [
        (None, "new"),
        ("new", "contacted"),
        ("contacted", "replied"),
    ]


def test_same_stage_or_value_only_changes_are_not_recorded(client):
    entry = create(client)
    client.patch(f"/api/pipeline/{entry['id']}", json={"stage": "new"})
    client.patch(f"/api/pipeline/{entry['id']}", json={"deal_value": "9000.00"})
    assert history(client, entry["id"]) == [(None, "new")]


def test_history_dates_are_in_utc(client):
    entry = create(client)
    response = client.get(f"/api/pipeline/{entry['id']}/history")
    changed_at = response.json()[0]["changed_at"]
    assert changed_at.endswith("Z") or changed_at.endswith("+00:00")


def test_history_of_missing_entry_returns_404(client):
    assert client.get("/api/pipeline/99/history").status_code == 404


def test_deleting_an_entry_deletes_its_history(client):
    entry = create(client)
    client.patch(f"/api/pipeline/{entry['id']}", json={"stage": "contacted"})
    client.delete(f"/api/pipeline/{entry['id']}")
    with Session(engine) as session:
        count = session.scalar(select(func.count()).select_from(StageChangeRow))
    assert count == 0


def create_deal(client, stage, value):
    response = client.post(
        "/api/pipeline/", json={**DEAL, "stage": stage, "deal_value": value}
    )
    assert response.status_code == 201
    return response.json()["id"]


def move(client, entry_id, *stages):
    for stage in stages:
        client.patch(f"/api/pipeline/{entry_id}", json={"stage": stage})


def metrics(client):
    response = client.get("/api/pipeline/metrics")
    assert response.status_code == 200
    return response.json()


def test_metrics_with_no_deals(client):
    body = metrics(client)
    assert body["total_deals"] == 0
    assert body["pipeline_value"] == "0.00"
    assert body["expected_revenue"] == "0.00"
    assert set(body["conversion_rates"].values()) == {None}


def test_metrics_expected_revenue_uses_the_stage_probability(client):
    create_deal(client, "new", "1000.00")  # 10% -> 100
    create_deal(client, "contacted", "2000.00")  # 20% -> 400
    create_deal(client, "meeting", "500.00")  # 60% -> 300
    body = metrics(client)
    assert body["total_deals"] == 3
    assert body["pipeline_value"] == "3500.00"
    assert body["expected_revenue"] == "800.00"
    assert body["by_stage"]["contacted"] == {"count": 1, "value": "2000.00"}
    assert body["by_stage"]["replied"] == {"count": 0, "value": "0.00"}


def test_metrics_conversion_rates_follow_the_history(client):
    create_deal(client, "new", "100.00")
    move(client, create_deal(client, "new", "100.00"), "contacted")
    move(client, create_deal(client, "new", "100.00"), "contacted", "replied")
    move(
        client, create_deal(client, "new", "100.00"), "contacted", "replied", "meeting"
    )
    rates = metrics(client)["conversion_rates"]
    assert rates == {
        "new_to_contacted": 75.0,
        "contacted_to_replied": 66.7,
        "replied_to_meeting": 50.0,
    }


def test_skipped_stages_count_as_passed(client):
    create_deal(client, "replied", "100.00")
    rates = metrics(client)["conversion_rates"]
    assert rates["new_to_contacted"] == 100.0
    assert rates["contacted_to_replied"] == 100.0
    assert rates["replied_to_meeting"] == 0.0
