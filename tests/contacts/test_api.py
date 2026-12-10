import pytest


@pytest.fixture
def contact_data(client):
    response = client.post(
        "/api/companies/",
        json={
            "name": "Example Company",
            "industry": "Technology",
            "country": "Spain",
            "size_range": "11-50",
        },
    )
    assert response.status_code == 201

    return {
        "company_id": response.json()["id"],
        "first_name": "Alice",
        "last_name": "Smith",
        "email": "alice@example.com",
        "job_title": "Manager",
    }


def test_create_and_read_contact(client, contact_data):
    response = client.post("/api/contacts/", json=contact_data)

    assert response.status_code == 201
    contact = response.json()
    assert contact["first_name"] == "Alice"
    assert contact["opted_out"] is False

    contact_id = contact["id"]

    response = client.get(f"/api/contacts/{contact_id}")
    assert response.status_code == 200
    assert response.json() == contact

    response = client.get("/api/contacts/")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_update_contact(client, contact_data):
    contact = client.post("/api/contacts/", json=contact_data).json()
    contact_id = contact["id"]

    contact_data["job_title"] = "Director"

    response = client.put(f"/api/contacts/{contact_id}", json=contact_data)

    assert response.status_code == 200
    assert response.json()["job_title"] == "Director"


def test_delete_contact(client, contact_data):
    contact = client.post("/api/contacts/", json=contact_data).json()
    contact_id = contact["id"]

    response = client.delete(f"/api/contacts/{contact_id}")

    assert response.status_code == 204
    assert client.get(f"/api/contacts/{contact_id}").status_code == 404
    assert client.get("/api/contacts/").json() == []


def test_opt_out_contact(client, contact_data):
    contact = client.post("/api/contacts/", json=contact_data).json()
    contact_id = contact["id"]

    response = client.patch(f"/api/contacts/{contact_id}/opt-out")

    assert response.status_code == 200
    assert response.json()["opted_out"] is True

    stats = client.get("/api/contacts/stats").json()

    assert stats["total_contacts"] == 1
    assert stats["reachable_contacts"] == 0
    assert stats["reachability_percentage"] == 0.0


def test_unknown_company(client, contact_data):
    contact_data["company_id"] = 999

    response = client.post("/api/contacts/", json=contact_data)

    assert response.status_code == 404


def test_invalid_contact(client, contact_data):
    contact_data["first_name"] = ""

    response = client.post("/api/contacts/", json=contact_data)

    assert response.status_code == 422


def test_missing_contact(client):
    assert client.get("/api/contacts/999").status_code == 404
    assert client.delete("/api/contacts/999").status_code == 404.0


def test_company_stats(client, contact_data):
    response = client.post("/api/contacts/", json=contact_data)
    assert response.status_code == 201

    company_id = contact_data["company_id"]
    response = client.get(f"/api/contacts/stats?company_id={company_id}")

    assert response.status_code == 200
    assert response.json() == {
        "total_contacts": 1,
        "reachable_contacts": 1,
        "reachability_percentage": 100.0,
    }


def test_unknown_company_stats(client):
    response = client.get("/api/contacts/stats?company_id=999")

    assert response.status_code == 404


def test_update_preserves_opt_out(client, contact_data):
    contact = client.post("/api/contacts/", json=contact_data).json()
    contact_id = contact["id"]

    response = client.patch(f"/api/contacts/{contact_id}/opt-out")
    assert response.status_code == 200

    contact_data["job_title"] = "Director"

    response = client.put(f"/api/contacts/{contact_id}", json=contact_data)

    assert response.status_code == 200
    assert response.json()["opted_out"] is True


def test_delete_contact_with_pipeline_entry(client, contact_data):
    contact = client.post("/api/contacts/", json=contact_data).json()
    contact_id = contact["id"]

    response = client.post(
        "/api/pipeline/",
        json={
            "contact_id": contact_id,
            "stage": "new",
            "deal_value": "1000.00",
        },
    )
    assert response.status_code == 201
    entry_id = response.json()["id"]

    response = client.delete(f"/api/contacts/{contact_id}")

    assert response.status_code == 204
    assert client.get(f"/api/contacts/{contact_id}").status_code == 404
    assert client.get(f"/api/pipeline/{entry_id}").status_code == 404
    assert client.get("/api/pipeline/").json() == []


def create_test_template(client):
    response = client.post(
        "/api/outreach/",
        json={
            "name": "First contact",
            "subject": "Hello {first_name}",
            "body": "Hello from Recon",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_test_draft(client, template_id, contact_id):
    response = client.post(
        "/api/outreach/drafts",
        json={
            "template_id": template_id,
            "contact_id": contact_id,
            "sender_name": "Pau",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_delete_contact_with_related_records(client, contact_data):
    response = client.post("/api/contacts/", json=contact_data)
    assert response.status_code == 201
    contact_id = response.json()["id"]

    response = client.post(
        "/api/contacts/",
        json={
            **contact_data,
            "first_name": "Bob",
            "email": "bob@example.com",
        },
    )
    assert response.status_code == 201
    other_id = response.json()["id"]

    template_id = create_test_template(client)

    create_test_draft(client, template_id, contact_id)
    other_draft_id = create_test_draft(client, template_id, other_id)

    response = client.post(
        "/api/pipeline/",
        json={
            "contact_id": contact_id,
            "stage": "new",
            "deal_value": "1000.00",
        },
    )
    assert response.status_code == 201
    entry_id = response.json()["id"]

    response = client.delete(f"/api/contacts/{contact_id}")

    assert response.status_code == 204
    assert client.get(f"/api/contacts/{contact_id}").status_code == 404
    assert client.get(f"/api/pipeline/{entry_id}").status_code == 404
    assert client.get("/api/pipeline/").json() == []

    drafts = client.get("/api/outreach/drafts").json()
    assert [draft["id"] for draft in drafts] == [other_draft_id]

    templates = client.get("/api/outreach/").json()
    assert [template["id"] for template in templates] == [template_id]

    assert client.get(f"/api/contacts/{other_id}").status_code == 200


def test_opted_out_contact_cannot_receive_new_drafts(client, contact_data):
    response = client.post("/api/contacts/", json=contact_data)
    assert response.status_code == 201
    contact_id = response.json()["id"]

    template_id = create_test_template(client)

    response = client.patch(f"/api/contacts/{contact_id}/opt-out")
    assert response.status_code == 200

    response = client.post(
        "/api/outreach/drafts",
        json={
            "template_id": template_id,
            "contact_id": contact_id,
            "sender_name": "Pau",
        },
    )

    assert response.status_code == 422
    assert "opted out" in response.json()["detail"]
    assert client.get("/api/outreach/drafts").json() == []
