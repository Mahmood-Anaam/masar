"""Security headers (NFR-01, design §10)."""

import pytest

pytestmark = pytest.mark.django_db


def _directive(csp: str, name: str) -> str:
    for part in csp.split(";"):
        part = part.strip()
        if part.startswith(name + " "):
            return part
    return ""


def test_csp_restricts_everything_to_self(logged_in_client):
    csp = logged_in_client.get("/ar/")["Content-Security-Policy"]
    assert "'self'" in _directive(csp, "default-src")
    script = _directive(csp, "script-src")
    assert "'self'" in script
    assert "unsafe-inline" not in script and "unsafe-eval" not in script
    assert "'none'" in _directive(csp, "frame-ancestors")
    assert "'self'" in _directive(csp, "form-action")
    assert "'none'" in _directive(csp, "object-src")


def test_frame_options_and_referrer_policy(logged_in_client):
    response = logged_in_client.get("/ar/")
    assert response["X-Frame-Options"] == "DENY"
    assert response["Referrer-Policy"] == "same-origin"
    assert response["X-Content-Type-Options"] == "nosniff"


def test_health_endpoint_also_sends_csp(logged_in_client):
    assert "Content-Security-Policy" in logged_in_client.get("/health/")
