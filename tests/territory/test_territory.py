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


MADRID_CIRCLE = {"latitude": 40.42, "longitude": -3.69}


def test_distance():
    madrid_to_barcelona = service.distance_km(40.4168, -3.7038, 41.3874, 2.1686)
    assert madrid_to_barcelona == pytest.approx(505, abs=3)
    across_the_date_line = service.distance_km(0, 179.5, 0, -179.5)
    assert across_the_date_line == pytest.approx(111, abs=1)


def test_circle(world):
    small = overview(world, **MADRID_CIRCLE, radius_km=5)
    assert [pin["name"] for pin in small["pins"]] == ["Acme"]
    assert small["place"] == "5 km around Madrid"
    assert small["areas"] == []
    assert overview(world, **MADRID_CIRCLE, radius_km=50)["companies"] == 2
    at_sea = overview(world, latitude=0, longitude=0, radius_km=10)
    assert (at_sea["companies"], at_sea["place"]) == (0, "Circle")


@pytest.mark.parametrize(
    "params",
    [
        {"radius_km": 5},
        MADRID_CIRCLE,
        MADRID_CIRCLE | {"radius_km": 0},
        MADRID_CIRCLE | {"radius_km": 5, "country_code": "ESP"},
    ],
)
def test_wrong_circle_is_rejected(client, params):
    assert client.get("/api/territory/", params=params).status_code == 422


def test_best_leads_use_the_enrichment_rules(world):
    assert overview(world)["best"] == []
    rules = [("job_title", "Head of Sales", 60), ("industry", "Software", 30)]
    for field, value, points in rules:
        rule = {"field": field, "value": value, "points": points}
        assert world.post("/api/enrichment/", json=rule).status_code == 201
    best = [(lead["name"], lead["score"]) for lead in overview(world)["best"]]
    assert best == [("Nina Ruiz", 90), ("Ana Ruiz", 30)]


def search(client, text):
    response = client.get("/api/territory/search", params={"q": text})
    assert response.status_code == 200
    return [(result["kind"], result["name"]) for result in response.json()]


def test_search(world):
    assert search(world, "spa") == [("country", "Spain")]
    assert search(world, "cordoba") == [("city", "Córdoba"), ("region", "Córdoba")]
    assert search(world, "ACME") == [("company", "Acme")]
    assert search(world, "nowhere") == []
    assert search(world, " ") == []
