from uuid import uuid4


def make_company(client):
    return client.post(
        "/api/companies/",
        json={
            "name": f"Acme {uuid4().hex[:6]}",
            "industry": "Fintech",
            "country": "Spain",
            "size_range": "11-50",
        },
    ).json()["id"]


def make_user(client):
    return client.post(
        "/api/users/",
        json={"name": "Ana", "email": f"ana-{uuid4().hex[:6]}@example.com"},
    ).json()["id"]


def contact_body(company_id, **extra):
    return {
        "company_id": company_id,
        "first_name": "Sam",
        "last_name": "Lee",
        "job_title": "CFO",
        **extra,
    }


def test_contact_can_have_an_owner(client):
    company_id = make_company(client)
    user_id = make_user(client)
    created = client.post(
        "/api/contacts/", json=contact_body(company_id, owner_id=user_id)
    )
    assert created.status_code == 201
    assert created.json()["owner_id"] == user_id


def test_contact_without_owner_still_works(client):
    created = client.post("/api/contacts/", json=contact_body(make_company(client)))
    assert created.status_code == 201
    assert created.json()["owner_id"] is None


def test_unknown_owner_is_rejected(client):
    response = client.post(
        "/api/contacts/", json=contact_body(make_company(client), owner_id=999999)
    )
    assert response.status_code == 404


def test_update_without_owner_keeps_the_owner(client):
    company_id = make_company(client)
    user_id = make_user(client)
    contact = client.post(
        "/api/contacts/", json=contact_body(company_id, owner_id=user_id)
    ).json()
    updated = client.put(
        f"/api/contacts/{contact['id']}", json=contact_body(company_id, job_title="CEO")
    )
    assert updated.status_code == 200
    assert updated.json()["job_title"] == "CEO"
    assert updated.json()["owner_id"] == user_id
