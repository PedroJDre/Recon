from fastapi.testclient import TestClient

from recon.main import app


def test_frontend_is_served():
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "Recon" in response.text


def test_frontend_assets_are_served():
    with TestClient(app) as client:
        for path in [
            "/styles.css",
            "/contacts.css",
            "/js/app.js",
            "/js/dashboard.js",
            "/js/contacts.js",
            "/js/map.js",
            "/js/funnel.js",
            "/fonts/schibsted-grotesk-latin.woff2",
            "/map.css",
            "/geo/countries.json",
            "/geo/regions/ESP.json",
            "/vendor/maplibre-gl.js",
            "/vendor/echarts.min.js",
            "/vendor/tabulator.min.js",
        ]:
            assert client.get(path).status_code == 200


def test_frontend_does_not_override_api_routes():
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
