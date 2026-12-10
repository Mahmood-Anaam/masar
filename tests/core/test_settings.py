"""Production settings must fail fast and be secure by default (Review Focus 3)."""

import importlib
import sys

import pytest
from django.core.exceptions import ImproperlyConfigured

PROD_ENV = {
    "DJANGO_SECRET_KEY": "x" * 60,
    "DATABASE_URL": "postgresql://u:p@db.example.com:5432/masar",
    "ALLOWED_HOSTS": "masar.wasmer.app",
    "CSRF_TRUSTED_ORIGINS": "https://masar.wasmer.app",
}


def _load_prod(monkeypatch, env):
    # Isolate from a developer's local .env file: only the given environment counts.
    monkeypatch.setattr("environ.Env.read_env", classmethod(lambda cls, *a, **k: None))
    for key in ["DJANGO_SECRET_KEY", "DJANGO_DEBUG", "DATABASE_URL", "ALLOWED_HOSTS"]:
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    for name in ["config.settings.prod", "config.settings.base"]:
        sys.modules.pop(name, None)
    return importlib.import_module("config.settings.prod")


def test_prod_settings_require_secret_key(monkeypatch):
    env = {k: v for k, v in PROD_ENV.items() if k != "DJANGO_SECRET_KEY"}
    with pytest.raises(ImproperlyConfigured):
        _load_prod(monkeypatch, env)


def test_prod_settings_security_flags(monkeypatch):
    prod = _load_prod(monkeypatch, PROD_ENV)
    assert prod.DEBUG is False
    assert prod.SECURE_SSL_REDIRECT is True
    assert prod.SESSION_COOKIE_SECURE is True
    assert prod.CSRF_COOKIE_SECURE is True
    assert prod.SECURE_HSTS_SECONDS == 31536000
    assert prod.ALLOWED_HOSTS == ["masar.wasmer.app"]
    assert prod.CSRF_TRUSTED_ORIGINS == ["https://masar.wasmer.app"]


def test_wsgi_exposes_app_for_wasmer():
    from config import wsgi

    assert wsgi.app is wsgi.application


def test_wsgi_application_setting_points_to_wasmer_entrypoint():
    """Wasmer reads WSGI_APPLICATION and expects a module-level ``app`` (starter template)."""
    from django.conf import settings

    assert settings.WSGI_APPLICATION == "config.wsgi.app"


def test_prod_serves_static_files_without_a_collectstatic_step(monkeypatch):
    """The Wasmer build may not run collectstatic with production secrets available, so
    production must not depend on a manifest produced at build time."""
    prod = _load_prod(monkeypatch, PROD_ENV)
    assert prod.WHITENOISE_USE_FINDERS is True
    backend = prod.STORAGES["staticfiles"]["BACKEND"]
    assert "Manifest" not in backend


def test_prod_always_uses_supabase_auth(monkeypatch):
    prod = _load_prod(monkeypatch, {**PROD_ENV, "MASAR_AUTH_PROVIDER": "fake"})
    assert prod.MASAR_AUTH_PROVIDER == "supabase"


def test_get_auth_provider_follows_settings(settings):
    from masar.accounts.auth_provider import (
        FakeAuthProvider,
        SupabaseAuthProvider,
        get_auth_provider,
        reset_auth_provider,
    )

    reset_auth_provider()
    assert isinstance(get_auth_provider(), FakeAuthProvider)
    settings.MASAR_AUTH_PROVIDER = "supabase"
    settings.SUPABASE_URL = "https://x.supabase.co"
    reset_auth_provider()
    assert isinstance(get_auth_provider(), SupabaseAuthProvider)
    reset_auth_provider()
