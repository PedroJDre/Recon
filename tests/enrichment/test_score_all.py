def test_scores_rank_everyone_and_match_the_single_score(world):
    rule = {"field": "job_title", "value": "CFO", "points": 80}
    assert world.post("/api/enrichment/", json=rule).status_code == 201

    data = world.get("/api/enrichment/scores").json()
    assert (data["contacts"], data["average"]) == (4, 20)
    first = data["best"][0]
    assert (first["name"], first["company"], first["score"]) == (
        "Luis Ruiz",
        "Acme",
        80,
    )
    single = world.get(f"/api/enrichment/score/{first['contact_id']}").json()
    assert (single["score"], single["reasons"]) == (first["score"], first["reasons"])


def test_scores_limit(world):
    assert len(world.get("/api/enrichment/scores?limit=2").json()["best"]) == 2
    assert world.get("/api/enrichment/scores?limit=0").status_code == 422


def test_scores_without_contacts(client):
    data = client.get("/api/enrichment/scores").json()
    assert data == {"contacts": 0, "average": None, "best": []}
