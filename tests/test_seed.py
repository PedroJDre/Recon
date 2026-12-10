import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from recon.companies import service as companies_service
from recon.db import Base
from recon.seed import FIXTURES, load_companies

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)


@pytest.fixture
def session():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_load_companies_adds_the_companies_of_the_file(session):
    added = load_companies(session)

    assert added == 20
    assert len(companies_service.list_companies(session)) == 20


def test_load_companies_twice_adds_nothing_the_second_time(session):
    load_companies(session)

    assert load_companies(session) == 0
    assert len(companies_service.list_companies(session)) == 20


def test_load_companies_keeps_a_missing_website_empty(session):
    load_companies(session)

    companies = companies_service.list_companies(session)
    verdant = next(c for c in companies if c.name == "Verdant Farms")
    assert verdant.website is None


def test_fixture_file_exists():
    assert (FIXTURES / "companies.csv").is_file()
