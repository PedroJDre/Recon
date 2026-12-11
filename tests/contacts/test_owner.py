def add_company(client):
    company = {
        "name": "Acme",
        "industry": "Fintech",
        "country": "Spain",
        "size_range": "11-50",
    }
    return client.post("/api/companies/", json=company).json()["id"]


def add_user(client):
    return client.post(
        "/api/users/", json={"name": "Ana", "email": "ana@example.com"}
    ).json()["id"]


def contact(company_id, **extra):
    return {
        "company_id": company_id,
        "first_name": "Sam",
        "last_name": "Lee",
        "job_title": "CFO",
        **extra,
    }


def test_contact_has_an_owner(client):
    owner_id = add_user(client)
    response = client.post(
        "/api/contacts/", json=contact(add_company(client), owner_id=owner_id)
    )
    assert response.status_code == 201
    assert response.json()["owner_id"] == owner_id


def test_owner_is_optional(client):
    response = client.post("/api/contacts/", json=contact(add_company(client)))
    assert response.status_code == 201
    assert response.json()["owner_id"] is None


def test_unknown_owner_returns_404(client):
    response = client.post(
        "/api/contacts/", json=contact(add_company(client), owner_id=999)
    )
    assert response.status_code == 404


def test_update_without_owner_keeps_the_owner(client):
    company_id = add_company(client)
    owner_id = add_user(client)
    created = client.post(
        "/api/contacts/", json=contact(company_id, owner_id=owner_id)
    ).json()
    response = client.put(
        f"/api/contacts/{created['id']}", json=contact(company_id, job_title="CEO")
    )
    assert response.json()["job_title"] == "CEO"
    assert response.json()["owner_id"] == owner_id


def test_deleting_the_owner_keeps_the_contact(client):
    owner_id = add_user(client)
    created = client.post(
        "/api/contacts/", json=contact(add_company(client), owner_id=owner_id)
    ).json()
    assert client.delete(f"/api/users/{owner_id}").status_code == 204
    response = client.get(f"/api/contacts/{created['id']}")
    assert response.status_code == 200
    assert response.json()["owner_id"] is None
