"""/health/ reports database and Supabase Auth reachability (Review Focus 2)."""

import httpx
import pytest
from django.db import OperationalError


@pytest.mark.django_db
def test_health_ok_without_supabase_configured(client, settings):
    settings.SUPABASE_URL = ""
    response = client.get("/health/")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["supabase_auth"] == "not_configured"
    assert "version" in body


def test_health_db_down_returns_503_without_details(client, monkeypatch):
    def boom(*args, **kwargs):
        raise OperationalError("could not connect to server: secret-host")

    monkeypatch.setattr("masar.core.views.connection.ensure_connection", boom)
    response = client.get("/health/")
    assert response.status_code == 503
    assert response.json()["database"] == "error"
    assert response.json()["status"] == "degraded"
    assert "secret-host" not in response.content.decode()


@pytest.mark.django_db
def test_health_checks_supabase_auth(client, settings, respx_mock):
    settings.SUPABASE_URL = "https://x.supabase.co"
    settings.SUPABASE_ANON_KEY = "anon"
    route = respx_mock.get("https://x.supabase.co/auth/v1/health").respond(200, json={})
    assert client.get("/health/").json()["supabase_auth"] == "ok"
    assert route.calls.last.request.headers["apikey"] == "anon"


@pytest.mark.django_db
def test_health_supabase_unreachable_is_reported_but_not_fatal(client, settings, respx_mock):
    settings.SUPABASE_URL = "https://x.supabase.co"
    settings.SUPABASE_ANON_KEY = "anon"
    respx_mock.get("https://x.supabase.co/auth/v1/health").mock(
        side_effect=httpx.ConnectError("down")
    )
    response = client.get("/health/")
    assert response.status_code == 200
    assert response.json()["supabase_auth"] == "error"
    assert response.json()["status"] == "degraded"


@pytest.mark.django_db
def test_health_is_never_cached(client):
    assert "no-cache" in client.get("/health/")["Cache-Control"]
