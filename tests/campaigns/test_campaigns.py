import pytest

from recon.campaigns import service as campaigns_service

SPAIN = {"country_code": "ESP"}


@pytest.fixture
def ready(world):
    template = {
        "name": "Hello",
        "subject": "Idea for {company_name}",
        "body": "Hi {first_name}, regards, {sender_name}",
    }
    assert world.post("/api/outreach/", json=template).status_code == 201
    return world


def create(client, audience, **changes):
    campaign = {
        "name": "Spring",
        "template_id": 1,
        "sender_name": "Pedro",
        "audience": audience,
    }
    return client.post("/api/campaigns/", json=campaign | changes)


def test_campaign_drafts_only_to_people_who_can_be_emailed(ready):
    response = create(ready, SPAIN)
    assert response.status_code == 201
    assert response.json()["drafts"] == 1
    assert response.json()["place"] == "Spain"
    drafts = ready.get("/api/outreach/drafts").json()
    assert [(d["contact_id"], d["subject"], d["body"]) for d in drafts] == [
        (1, "Idea for Acme", "Hi Ana, regards, Pedro")
    ]


def test_place_names(ready):
    city = SPAIN | {"region_code": "ESP-MAD", "city": "Madrid"}
    assert create(ready, city).json()["place"] == "Madrid, Spain"
    everywhere = create(ready, {}).json()
    assert (everywhere["place"], everywhere["drafts"]) == ("Worldwide", 2)


def test_campaigns_are_listed_newest_first(ready):
    create(ready, SPAIN, name="First")
    create(ready, {}, name="Second")
    names = [c["name"] for c in ready.get("/api/campaigns/").json()]
    assert names == ["Second", "First"]


def test_audience_without_reachable_people_is_rejected(ready):
    assert create(ready, SPAIN | {"industry": "Energy"}).status_code == 422
    assert ready.get("/api/campaigns/").json() == []


def test_audience_over_the_limit_is_rejected(ready, monkeypatch):
    monkeypatch.setattr(campaigns_service, "MAX_RECIPIENTS", 1)
    assert create(ready, {}).status_code == 422
    assert ready.get("/api/outreach/drafts").json() == []


def test_unknown_template(ready):
    assert create(ready, SPAIN, template_id=99).status_code == 404


def test_erasing_a_contact_removes_their_draft_from_the_campaign(ready):
    create(ready, {})
    assert ready.delete("/api/contacts/1").status_code == 204
    assert ready.get("/api/campaigns/").json()[0]["drafts"] == 1
