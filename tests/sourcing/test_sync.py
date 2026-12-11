from recon.sourcing import sync
from recon.sourcing.providers.base import Provider

MOCK = {"name": "Mock data", "kind": "mock"}


def test_sync_adds_companies_and_contacts(client):
    client.post("/api/sourcing/", json=MOCK)
    response = client.post("/api/sourcing/1/sync")
    assert response.status_code == 201
    run = response.json()
    assert run["status"] == "success"
    assert run["companies_added"] == 20
    assert run["contacts_added"] == 50
    assert run["duplicates_skipped"] == 0

    assert len(client.get("/api/companies/").json()) == 20
    contacts = client.get("/api/contacts/").json()
    assert len(contacts) == 50
    assert all(contact["email"].endswith("@example.com") for contact in contacts)


def test_running_sync_twice_adds_nothing_new(client):
    client.post("/api/sourcing/", json=MOCK)
    client.post("/api/sourcing/1/sync")
    run = client.post("/api/sourcing/1/sync").json()
    assert run["companies_added"] == 0
    assert run["contacts_added"] == 0
    assert run["duplicates_skipped"] == 70
    assert len(client.get("/api/companies/").json()) == 20


def test_unknown_kind_records_a_failed_run(client):
    client.post("/api/sourcing/", json={"name": "Unknown", "kind": "nothing"})
    run = client.post("/api/sourcing/1/sync").json()
    assert run["status"] == "failed"
    assert run["companies_added"] == 0


def test_inactive_or_missing_source_cannot_sync(client):
    client.post("/api/sourcing/", json={**MOCK, "is_active": False})
    assert client.post("/api/sourcing/1/sync").status_code == 409
    assert client.post("/api/sourcing/99/sync").status_code == 404


def test_runs_are_listed_newest_first(client):
    client.post("/api/sourcing/", json=MOCK)
    client.post("/api/sourcing/1/sync")
    client.post("/api/sourcing/1/sync")
    runs = client.get("/api/sourcing/runs").json()
    assert [run["id"] for run in runs] == [2, 1]


def test_stats(client):
    assert client.get("/api/sourcing/stats").json() == {
        "total_runs": 0,
        "success_rate": 0,
        "average_records_per_run": 0,
    }
    client.post("/api/sourcing/", json=MOCK)
    client.post("/api/sourcing/", json={"name": "Unknown", "kind": "nothing"})
    client.post("/api/sourcing/1/sync")
    client.post("/api/sourcing/2/sync")
    assert client.get("/api/sourcing/stats").json() == {
        "total_runs": 2,
        "success_rate": 50.0,
        "average_records_per_run": 35.0,
    }


def test_deleting_a_source_deletes_its_runs(client):
    client.post("/api/sourcing/", json=MOCK)
    client.post("/api/sourcing/1/sync")
    client.delete("/api/sourcing/1")
    assert client.get("/api/sourcing/runs").json() == []


class NoEmailProvider(Provider):
    def fetch_companies(self):
        company = {"name": "Test Co", "website": "", "industry": "Software"}
        return [{**company, "country": "Spain", "size_range": "1-10"}]

    def fetch_contacts(self):
        person = {"company_name": "Test Co", "first_name": "Ana", "last_name": "Diaz"}
        return [{**person, "email": "", "job_title": "CEO"}]


class BrokenProvider(NoEmailProvider):
    def fetch_contacts(self):
        raise OSError("the provider is down")


def test_contact_without_email_is_skipped(client, monkeypatch):
    monkeypatch.setitem(sync.PROVIDERS, "test", NoEmailProvider)
    client.post("/api/sourcing/", json={"name": "Test", "kind": "test"})
    run = client.post("/api/sourcing/1/sync").json()
    assert run["status"] == "success"
    assert run["companies_added"] == 1
    assert run["contacts_added"] == 0
    assert run["duplicates_skipped"] == 1


def test_provider_error_records_a_failed_run(client, monkeypatch):
    monkeypatch.setitem(sync.PROVIDERS, "test", BrokenProvider)
    client.post("/api/sourcing/", json={"name": "Test", "kind": "test"})
    response = client.post("/api/sourcing/1/sync")
    assert response.status_code == 201
    assert response.json()["status"] == "failed"


def test_sync_does_not_restore_erased_contacts(client):
    source = client.post(
        "/api/sourcing/",
        json={"name": "GDPR regression source", "kind": "mock"},
    )
    assert source.status_code == 201
    source_id = source.json()["id"]

    response = client.post(f"/api/sourcing/{source_id}/sync")
    assert response.status_code == 201
    assert response.json()["status"] == "success"

    contacts = client.get("/api/contacts/").json()
    deleted = contacts[0]
    email = deleted["email"].strip().lower()

    response = client.delete(f"/api/contacts/{deleted['id']}")
    assert response.status_code == 204

    response = client.post(f"/api/sourcing/{source_id}/sync")
    assert response.status_code == 201
    assert response.json()["status"] == "success"
    assert response.json()["contacts_added"] == 0

    remaining = client.get("/api/contacts/").json()

    assert len(remaining) == len(contacts) - 1
    assert all(
        (contact["email"] or "").strip().lower() != email
        for contact in remaining
    )
