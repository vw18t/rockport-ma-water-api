"""Tests for the web app served alongside the API."""

from fastapi.testclient import TestClient

from water_supply.main import app

client = TestClient(app)


def test_root_serves_the_web_app() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Rockport Water Supply" in response.text


def test_every_file_the_app_needs_is_served() -> None:
    manifest = client.get("/manifest.webmanifest").json()
    paths = ["app.css", "app.js", "sw.js", "icons/apple-touch-icon.png", *(icon["src"] for icon in manifest["icons"])]

    for path in paths:
        assert client.get(f"/{path}").status_code == 200, path


def test_api_routes_are_not_hidden_by_the_web_app() -> None:
    assert client.get("/api/health").json() == {"status": "healthy"}
    assert client.get("/api/no-such-route").status_code == 404
