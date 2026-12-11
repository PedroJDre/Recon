from uuid import uuid4

from fastapi.testclient import TestClient

from recon.main import app


def make_contact(client, industry, job_title):
    company = {
        "name": f"Co-{uuid4().hex[:8]}",
        "website": None,
        "industry": industry,
        "country": "Luxembourg",
        "size_range": "11-50",
    }
    company_id = client.post("/api/companies/", json=company).json()["id"]
    contact = {
        "company_id": company_id,
        "first_name": "Ana",
        "last_name": "Lopez",
        "email": None,
        "job_title": job_title,
    }
    return client.post("/api/contacts/", json=contact).json()["id"]


def add_rule(client, field, value, points):
    rule = {"field": field, "value": value, "points": points}
    client.post("/api/enrichment/", json=rule)


def test_score_adds_matching_rules():
    with TestClient(app) as client:
        industry = f"ind-{uuid4().hex[:8]}"
        title = f"title-{uuid4().hex[:8]}"
        contact_id = make_contact(client, industry, title)
        add_rule(client, "industry", industry, 30)
        add_rule(client, "job_title", title, 40)
        result = client.get(f"/api/enrichment/score/{contact_id}")
        assert result.status_code == 200
        assert result.json()["score"] == 70
        assert len(result.json()["reasons"]) == 2


def test_score_is_capped_at_100():
    with TestClient(app) as client:
        industry = f"ind-{uuid4().hex[:8]}"
        title = f"title-{uuid4().hex[:8]}"
        contact_id = make_contact(client, industry, title)
        add_rule(client, "industry", industry, 80)
        add_rule(client, "job_title", title, 80)
        result = client.get(f"/api/enrichment/score/{contact_id}")
        assert result.json()["score"] == 100


def test_score_missing_contact_returns_404():
    with TestClient(app) as client:
        assert client.get("/api/enrichment/score/999999").status_code == 404
