"""Error branches of account services: provider outages and weak passwords."""

import pytest
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from django.views import View

from masar.accounts import services
from masar.accounts.auth_provider import ProviderUnavailable, WeakPassword
from masar.core.permissions import Action, PermissionRequiredMixin

from ..conftest import PASSWORD

pytestmark = pytest.mark.django_db
NEW = "Brand-new-pass-77"


@pytest.fixture(autouse=True)
def site_url(settings):
    settings.MASAR_SITE_URL = "https://masar.example"


def raise_(exc):
    def _raise(*args, **kwargs):
        raise exc

    return _raise


def start_recovery(client, fake_auth, registered_user):
    user = registered_user()
    client.post("/ar/auth/forgot-password/", {"email": user.email})
    token = fake_auth.sent_emails[-1]["token_hash"]
    client.get(f"/auth/confirm?token_hash={token}&type=recovery")
    return user


def test_confirm_when_provider_down_returns_503(client, fake_auth, registered_user):
    registered_user()
    client.post("/ar/auth/forgot-password/", {"email": "user@example.com"})
    token = fake_auth.sent_emails[-1]["token_hash"]
    fake_auth.available = False
    response = client.get(f"/auth/confirm?token_hash={token}&type=recovery")
    assert response.status_code == 503
    assert "غير متاحة مؤقتًا" in response.content.decode()


def test_set_password_weak_per_provider(client, fake_auth, registered_user, monkeypatch):
    start_recovery(client, fake_auth, registered_user)
    monkeypatch.setattr(fake_auth, "update_password", raise_(WeakPassword("weak")))
    response = client.post("/ar/auth/set-password/", {"password1": NEW, "password2": NEW})
    assert response.status_code == 200
    assert "سياسة الأمان" in response.content.decode()


def test_set_password_provider_down(client, fake_auth, registered_user, monkeypatch):
    start_recovery(client, fake_auth, registered_user)
    monkeypatch.setattr(fake_auth, "update_password", raise_(ProviderUnavailable("down")))
    response = client.post("/ar/auth/set-password/", {"password1": NEW, "password2": NEW})
    assert "غير متاحة مؤقتًا" in response.content.decode()
    assert "masar_pending_password" in client.session  # can retry


def login(client, registered_user):
    user = registered_user()
    client.post("/ar/auth/login/", {"email": user.email, "password": PASSWORD})
    return user


def test_change_password_provider_down(client, fake_auth, registered_user):
    login(client, registered_user)
    fake_auth.available = False
    response = client.post(
        "/ar/auth/change-password/",
        {"current_password": PASSWORD, "password1": NEW, "password2": NEW},
    )
    assert "غير متاحة مؤقتًا" in response.content.decode()


@pytest.mark.parametrize("exc", [WeakPassword("weak"), ProviderUnavailable("down")])
def test_change_password_update_errors(client, fake_auth, registered_user, monkeypatch, exc):
    login(client, registered_user)
    monkeypatch.setattr(fake_auth, "update_password", raise_(exc))
    response = client.post(
        "/ar/auth/change-password/",
        {"current_password": PASSWORD, "password1": NEW, "password2": NEW},
    )
    assert response.status_code == 200


def test_resend_invite_provider_down(client, fake_auth, registered_user, make_user):
    admin = registered_user("admin@example.com", roles=("ADMIN",))
    client.force_login(admin)
    target = make_user("pending@example.com")
    fake_auth.available = False
    response = client.post(f"/ar/users/{target.pk}/resend-invite/", follow=True)
    assert "غير متاحة مؤقتًا" in response.content.decode()


def test_services_refuse_non_admin_actor(make_user, fake_auth):
    viewer = make_user("viewer@example.com", roles=("VIEWER",))
    with pytest.raises(PermissionDenied):
        services.invite_user(
            viewer, email="x@example.com", full_name="", roles={"VIEWER"}, language="ar"
        )


def test_sign_out_for_anonymous_request_is_harmless(client):
    from django.contrib.auth.models import AnonymousUser
    from django.contrib.sessions.backends.db import SessionStore

    request = RequestFactory().post("/")
    request.user = AnonymousUser()
    request.session = SessionStore()
    services.sign_out(request)


def test_permission_required_mixin(make_user):
    class Protected(PermissionRequiredMixin, View):
        required_action = Action.MANAGE_USERS

        def get(self, request):
            return "ok"

    request = RequestFactory().get("/")
    request.user = make_user("viewer@example.com", roles=("VIEWER",))
    with pytest.raises(PermissionDenied):
        Protected.as_view()(request)
    request.user = make_user("admin@example.com", roles=("ADMIN",))
    assert Protected.as_view()(request) == "ok"
