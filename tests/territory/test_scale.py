"""Tests for what keeps Recon fast with about 100,000 companies: pages, filters
done by the database, the lights of the map, the limit of pins, the cache and
the loader of the real companies."""

import csv
import gzip

from sqlalchemy import select

from recon import cache
from recon.companies.models import CompanyRow
from recon.contacts.models import ContactRow
from recon.territory import service, world
from recon.territory.models import CompanyLocationRow


def test_companies_come_in_pages_with_the_total_in_a_header(world):
    response = world.get("/api/companies/", params={"skip": 1, "limit": 2})
    assert response.status_code == 200
    assert response.headers["X-Total-Count"] == "4"
    assert [c["name"] for c in response.json()] == ["Bolt", "Cima"]


def test_companies_without_limit_are_all_returned(world):
    assert len(world.get("/api/companies/").json()) == 4


def test_company_search_looks_at_name_industry_and_country(world):
    def names(**params):
        return [c["name"] for c in world.get("/api/companies/", params=params).json()]

    assert names(q="cim") == ["Cima"]
    assert names(q="software") == ["Acme", "Cima"]
    assert names(q="france") == ["Dune"]
    assert names(ids="2,4") == ["Bolt", "Dune"]


def test_company_ids_must_be_a_list_of_numbers(world):
    assert world.get("/api/companies/", params={"ids": "1,x"}).status_code == 422


def test_contacts_come_in_pages_and_can_be_filtered(world):
    response = world.get("/api/contacts/", params={"limit": 1})
    assert response.headers["X-Total-Count"] == "4"
    assert len(response.json()) == 1

    def names(**params):
        found = world.get("/api/contacts/", params=params).json()
        return [c["first_name"] for c in found]

    assert names(company_id=1) == ["Ana", "Luis"]
    assert names(q="sales") == ["Marta", "Nina"]
    assert names(status="no_email") == ["Marta"]
    assert names(status="reachable", company_id=3) == ["Nina"]


def test_contact_status_must_be_known(world):
    response = world.get("/api/contacts/", params={"status": "lost"})
    assert response.status_code == 422


def test_lights_are_every_office_of_the_audience(world):
    lights = world.get("/api/territory/lights").json()
    assert len(lights) == 3
    assert [-3.69, 40.42] in lights
    spain = world.get("/api/territory/lights", params={"country_code": "ESP"})
    assert len(spain.json()) == 2


def test_overview_sends_a_limited_number_of_pins(world, monkeypatch):
    monkeypatch.setattr(service, "MAX_PINS", 1)
    data = world.get("/api/territory/").json()
    assert data["companies"] == 3
    assert len(data["pins"]) == 1


def test_the_cache_forgets_its_answers_after_a_change(world):
    assert world.get("/api/territory/").json()["companies"] == 3
    place = {
        "country_code": "FRA",
        "country": "France",
        "region_code": "FRA-PAR",
        "region": "Paris",
        "city": "Paris",
        "latitude": 48.86,
        "longitude": 2.35,
    }
    world.put("/api/territory/companies/4/location", json=place)
    assert world.get("/api/territory/").json()["companies"] == 4


def test_remember_keeps_an_answer_until_it_is_forgotten():
    answers = iter([1, 2])
    assert cache.remember("test", lambda: next(answers)) == 1
    assert cache.remember("test", lambda: next(answers)) == 1
    cache.forget()
    assert cache.remember("test", lambda: next(answers)) == 2


def test_an_answer_worked_out_during_a_change_is_not_kept():
    def slow_answer():
        cache.forget()  # Somebody saves a change meanwhile.
        return "old"

    assert cache.remember("during", slow_answer) == "old"
    assert cache.remember("during", lambda: "new") == "new"


ROW = {
    "name": "Real Co",
    "website": "https://www.real.example.org/about",
    "industry": "Software",
    "country": "Spain",
    "size_range": "Unknown",
    "country_code": "ESP",
    "region_code": "ESP-MAD",
    "region": "Madrid",
    "city": "Madrid",
    "latitude": "40.42",
    "longitude": "-3.69",
    "wikidata_id": "Q1",
}


def write_world(path, rows):
    with gzip.open(path, "wt", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(ROW))
        writer.writeheader()
        writer.writerows(rows)


def test_load_world_adds_each_company_once_with_its_place_and_people(session, tmp_path):
    path = tmp_path / "world.csv.gz"
    write_world(path, [ROW, ROW | {"name": "Other Co", "wikidata_id": "Q2"}])

    assert world.load_world(session, path, batch=1) == 2
    assert world.load_world(session, path) == 0

    assert session.scalar(select(CompanyRow.id).where(CompanyRow.name == "Real Co"))
    assert len(session.scalars(select(CompanyLocationRow)).all()) == 2
    people = session.scalars(select(ContactRow)).all()
    assert 2 <= len(people) <= 6
    emails = [p.email for p in people if p.email]
    assert all(email.endswith("@real-example-org.example.com") for email in emails)


def test_invented_people_are_the_same_every_time():
    first = world.invent_people(7, ROW, set())
    assert world.invent_people(7, ROW, set()) == first


def test_mail_domain_never_points_to_a_real_one():
    assert world.mail_domain("https://www.acme.com/x", "Acme") == "acme-com.example.com"
    assert world.mail_domain(None, "Café Ltd") == "caf-ltd.example.com"


def test_the_world_file_has_real_companies():
    rows = world.read_world()
    first = next(rows)
    assert set(ROW) <= set(first)
    assert first["website"].startswith("http")
