import pytest

from recon.contacts import service as contacts_service
from recon.territory import seed, service
from recon.territory.schemas import Audience


def overview(client, **params):
    response = client.get("/api/territory/", params=params)
    assert response.status_code == 200
    return response.json()


def test_world_is_grouped_by_country(world):
    data = overview(world)
    assert (data["companies"], data["contacts"], data["reachable"]) == (3, 4, 2)
    assert data["unlocated"] == 1
    areas = [(area["code"], area["contacts"]) for area in data["areas"]]
    assert areas == [("ESP", 3), ("ARG", 1)]
    assert len(data["pins"]) == 3


def test_country_is_grouped_by_region_and_region_by_city(world):
    country = overview(world, country_code="ESP")
    assert [a["name"] for a in country["areas"]] == ["Madrid"]
    region = overview(world, country_code="ESP", region_code="ESP-MAD")
    assert [a["name"] for a in region["areas"]] == ["Madrid", "Getafe"]


def test_city_lists_its_companies_and_no_smaller_areas(world):
    data = overview(world, country_code="ESP", region_code="ESP-MAD", city="Getafe")
    assert data["areas"] == []
    assert [pin["name"] for pin in data["pins"]] == ["Bolt"]


def test_filters(world):
    assert overview(world, industry="Software")["companies"] == 2
    assert overview(world, size_range="51-200")["companies"] == 1
    sales = overview(world, job_title="sales")
    assert (sales["companies"], sales["contacts"], sales["reachable"]) == (2, 2, 1)


def test_blank_filters_mean_any(world):
    assert overview(world, industry="", job_title=" ")["companies"] == 3


@pytest.mark.parametrize("params", [{"region_code": "ESP-MAD"}, {"city": "Madrid"}])
def test_place_without_its_parent_is_rejected(client, params):
    assert client.get("/api/territory/", params=params).status_code == 422


def test_empty_database(client):
    data = overview(client)
    assert data["companies"] == 0
    assert data["areas"] == []


def test_company_detail_says_who_can_be_emailed(world):
    data = world.get("/api/territory/companies/1").json()
    assert data["location"]["city"] == "Madrid"
    people = [(person["name"], person["reachable"]) for person in data["people"]]
    assert people == [("Ana Ruiz", True), ("Luis Ruiz", False)]
    assert world.get("/api/territory/companies/4").status_code == 404
    assert world.get("/api/territory/companies/99").status_code == 404


def test_place_move_and_remove_a_location(world):
    place = world.get("/api/territory/companies/3").json()["location"]
    path = "/api/territory/companies/4/location"
    assert [c["name"] for c in world.get("/api/territory/unlocated").json()] == ["Dune"]
    assert world.put(path, json=place).status_code == 200
    assert world.get("/api/territory/unlocated").json() == []
    assert world.put(path, json=place | {"city": "Cosquín"}).json()["city"] == "Cosquín"
    assert world.delete(path).status_code == 204
    assert world.delete(path).status_code == 404


def test_location_is_validated(world):
    place = world.get("/api/territory/companies/3").json()["location"]
    path = "/api/territory/companies/{}/location"
    wrong = place | {"latitude": 91}
    assert world.put(path.format(4), json=wrong).status_code == 422
    assert world.put(path.format(99), json=place).status_code == 404


def test_deleting_a_company_deletes_its_location(world):
    contact = world.get("/api/territory/companies/3").json()["people"][0]
    assert world.delete(f"/api/contacts/{contact['id']}").status_code == 204
    assert world.delete("/api/companies/3").status_code == 204
    assert overview(world)["companies"] == 2


def test_seed_loads_once_and_places_every_company(session):
    ids = seed.load_companies(session)
    added = seed.load_contacts(session, ids)
    assert added == len(seed.read_rows("contacts.csv"))
    assert service.list_unlocated(session) == []
    spain = service.overview(session, Audience(country_code="ESP"))
    assert sum(area.contacts for area in spain.areas) == spain.contacts

    assert seed.load_companies(session) == ids
    assert seed.load_contacts(session, ids) == 0

    erased = next(c for c in contacts_service.list_contacts(session) if c.email)
    contacts_service.delete_contact(session, erased.id)
    assert seed.load_contacts(session, ids) == 0
