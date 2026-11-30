"""Health endpoint must be honest and network-free."""

from app.config import settings


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ok", "degraded"}
    assert body["db"] == "ok"
    assert body["sie"] in {"configured", "missing"}
    assert body["version"]
    assert body["time"]


def test_health_reports_missing_sie(client, monkeypatch):
    monkeypatch.setattr(settings, "sie_api_key", "")
    monkeypatch.setattr(settings, "sie_base_url", "https://api.superlinked.com")
    monkeypatch.setattr(settings, "sie_enabled", True)
    body = client.get("/health").json()
    assert body["sie"] == "missing"
    assert body["db"] == "ok"
    assert "http" not in body["db"]


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "name": "PikSetu",
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }
