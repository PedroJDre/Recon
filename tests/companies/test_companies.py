import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from recon.companies.api import router as companies_router
from recon.companies.models import CompanyRow
from recon.companies.service import size_midpoint
from recon.contacts.api import router as contacts_router
from recon.db import Base, get_session

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)


def override_get_session():
    with Session(engine) as session:
        yield session


app = FastAPI()
app.include_router(companies_router)
app.include_router(contacts_router)
app.dependency_overrides[get_session] = override_get_session

ACME = {
    "name": "Acme",
    "website": "https://acme.example.com",
    "industry": "Software",
    "country": "Spain",
    "size_range": "11-50",
}
GLOBEX = {
    "name": "Globex",
    "website": None,
    "industry": "Logistics",
    "country": "France",
    "size_range": "51-200",
}


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def create(client, company):
    response = client.post("/api/companies/", json=company)
    assert response.status_code == 201
    return response.json()


def test_sql_server_company_text_columns():
    dialect = mssql.dialect()
    table = CompanyRow.__table__
    assert {
        c.name: (c.type.compile(dialect=dialect), c.nullable)
        for c in table.columns
        if c.name != "id"
    } == {
        "name": ("NVARCHAR(200)", False),
        "website": ("NVARCHAR(200)", True),
        "industry": ("VARCHAR(100)", False),
        "country": ("NVARCHAR(100)", False),
        "size_range": ("VARCHAR(20)", False),
    }
    assert {i.name: i.columns.keys() for i in table.indexes} == {
        "ix_companies_name": ["name"],
        "ix_companies_country": ["country"],
        "ix_companies_industry": ["industry"],
    }


def test_create_and_list_companies(client):
    created = create(client, ACME)

    response = client.get("/api/companies/")

    assert response.status_code == 200
    assert response.json() == [created]


def test_create_duplicate_company_returns_409(client):
    create(client, ACME)

    response = client.post("/api/companies/", json=ACME)

    assert response.status_code == 409


def test_create_invalid_company_returns_422(client):
    response = client.post("/api/companies/", json={**ACME, "name": ""})

    assert response.status_code == 422


def test_get_company(client):
    created = create(client, ACME)

    response = client.get(f"/api/companies/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_missing_company_returns_404(client):
    response = client.get("/api/companies/999")

    assert response.status_code == 404


def test_update_company(client):
    created = create(client, ACME)
    changed = {**ACME, "industry": "Fintech", "size_range": "201-500"}

    response = client.put(f"/api/companies/{created['id']}", json=changed)

    assert response.status_code == 200
    assert response.json() == {**changed, "id": created["id"]}
    assert client.get(f"/api/companies/{created['id']}").json() == response.json()


def test_update_company_keeping_its_own_name_is_allowed(client):
    created = create(client, ACME)

    response = client.put(f"/api/companies/{created['id']}", json=ACME)

    assert response.status_code == 200


def test_update_company_to_an_existing_one_returns_409(client):
    create(client, ACME)
    globex = create(client, GLOBEX)

    response = client.put(
        f"/api/companies/{globex['id']}",
        json={**GLOBEX, "name": ACME["name"], "country": ACME["country"]},
    )

    assert response.status_code == 409


def test_update_missing_company_returns_404(client):
    response = client.put("/api/companies/999", json=ACME)

    assert response.status_code == 404


def test_update_with_invalid_data_returns_422(client):
    created = create(client, ACME)

    response = client.put(
        f"/api/companies/{created['id']}", json={**ACME, "country": ""}
    )

    assert response.status_code == 422


def test_delete_company(client):
    created = create(client, ACME)

    response = client.delete(f"/api/companies/{created['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/companies/{created['id']}").status_code == 404
    assert client.get("/api/companies/").json() == []


def test_delete_missing_company_returns_404(client):
    response = client.delete("/api/companies/999")

    assert response.status_code == 404


def test_delete_company_with_contacts_returns_409(client):
    created = create(client, ACME)
    contact = {
        "company_id": created["id"],
        "first_name": "Ana",
        "last_name": "Lopez",
        "email": "ana@example.com",
        "job_title": "CTO",
    }
    assert client.post("/api/contacts/", json=contact).status_code == 201

    response = client.delete(f"/api/companies/{created['id']}")

    assert response.status_code == 409
    assert client.get(f"/api/companies/{created['id']}").status_code == 200


def test_summary_of_no_companies(client):
    response = client.get("/api/companies/summary")

    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "by_industry": {},
        "by_country": {},
        "average_size": None,
    }


def test_summary_counts_by_industry_and_country(client):
    create(client, ACME)
    create(client, GLOBEX)
    create(client, {**ACME, "name": "Initech", "country": "France"})

    response = client.get("/api/companies/summary")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert body["by_industry"] == {"Software": 2, "Logistics": 1}
    assert body["by_country"] == {"France": 2, "Spain": 1}


def test_summary_average_size_uses_the_middle_of_each_range(client):
    create(client, ACME)
    create(client, GLOBEX)

    response = client.get("/api/companies/summary")

    assert response.json()["average_size"] == 78.0


def test_summary_average_size_ignores_ranges_it_cannot_read(client):
    create(client, ACME)
    create(client, {**GLOBEX, "size_range": "unknown"})

    response = client.get("/api/companies/summary")

    assert response.json()["average_size"] == 30.5


@pytest.mark.parametrize(
    ("size_range", "expected"),
    [
        ("1-10", 5.5),
        ("11-50", 30.5),
        ("1,001-5,000", 3000.5),
        ("10001+", 10001.0),
        ("unknown", None),
        ("", None),
        ("10-", None),
    ],
)
def test_size_midpoint(size_range, expected):
    assert size_midpoint(size_range) == expected
