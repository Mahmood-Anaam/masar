"""Sign-in, sign-out and login-required default (AUTH-01, 05, 06; Review Focus 1, 3, 4)."""

import pytest
from django.urls import reverse

from masar.audit.models import AuditAction, AuditEvent

from ..conftest import PASSWORD

pytestmark = pytest.mark.django_db
LOGIN = "/ar/auth/login/"
GENERIC = "البريد الإلكتروني أو كلمة المرور غير صحيحة"


def post_login(client, email="user@example.com", password=PASSWORD, url=LOGIN, **extra):
    return client.post(url, {"email": email, "password": password, **extra})


def test_anonymous_page_redirects_to_login(client):
    response = client.get("/ar/")
    assert response.status_code == 302
    assert response.url.startswith("/ar/auth/login/?next=/ar/")


def test_health_and_login_page_stay_public(client, fake_auth):
    assert client.get("/health/").status_code == 200
    page = client.get(LOGIN)
    assert page.status_code == 200
    assert 'name="password"' in page.content.decode()


def test_login_page_has_no_signup_link(client, fake_auth):
    html = client.get(LOGIN).content.decode().lower()
    assert "sign up" not in html and "register" not in html


def test_login_success_creates_session_and_audits(client, registered_user):
    user = registered_user()
    response = post_login(client)
    assert response.status_code == 302 and response.url == "/ar/"
    assert int(client.session["_auth_user_id"]) == user.pk
    event = AuditEvent.objects.get(action=AuditAction.LOGIN)
    assert event.actor == user


def test_login_email_is_case_insensitive(client, registered_user):
    registered_user()
    assert post_login(client, email="USER@Example.com").status_code == 302


def test_login_redirects_to_preferred_language(client, registered_user):
    registered_user(language="en")
    response = post_login(client, next="/ar/")
    assert response.url == "/en/"
    assert response.cookies["django_language"].value == "en"


def test_login_follows_safe_next(client, registered_user):
    registered_user()
    assert post_login(client, next="/ar/styleguide/").url == "/ar/styleguide/"


@pytest.mark.parametrize("bad", ["//evil.com/", "https://evil.com/x", "http:///evil.com"])
def test_login_rejects_external_next(client, registered_user, bad):
    registered_user()
    assert post_login(client, next=bad).url == "/ar/"


def test_login_wrong_password_generic_message(client, registered_user):
    registered_user()
    response = post_login(client, password="wrong-password")
    assert response.status_code == 200
    assert GENERIC in response.content.decode()
    assert "_auth_user_id" not in client.session
    event = AuditEvent.objects.get(action=AuditAction.LOGIN_FAILED)
    assert event.changes == {"reason": "invalid", "email": "user@example.com"}


def test_login_unknown_email_same_message(client, fake_auth):
    response = post_login(client, email="nobody@example.com")
    assert GENERIC in response.content.decode()


def test_login_unknown_local_user_fails(client, fake_auth):
    fake_auth.add_user("ghost@example.com", PASSWORD)  # exists in Supabase only
    response = post_login(client, email="ghost@example.com")
    assert GENERIC in response.content.decode()
    assert "_auth_user_id" not in client.session
    assert AuditEvent.objects.get(action=AuditAction.LOGIN_FAILED).changes["reason"] == (
        "no_local_user"
    )


def test_login_inactive_user_fails(client, registered_user):
    registered_user(active=False)
    response = post_login(client)
    assert GENERIC in response.content.decode()
    assert "_auth_user_id" not in client.session


def test_login_links_supabase_uid_on_first_login(client, make_user, fake_auth):
    user = make_user("new@example.com")
    uid = fake_auth.add_user("new@example.com", PASSWORD)
    assert post_login(client, email="new@example.com").status_code == 302
    user.refresh_from_db()
    assert user.supabase_uid == uid


def test_login_rejects_mismatched_uid(client, make_user, fake_auth):
    import uuid

    make_user("x@example.com", uid=uuid.uuid4())
    fake_auth.add_user("x@example.com", PASSWORD)
    assert GENERIC in post_login(client, email="x@example.com").content.decode()


def test_login_locked_after_failures(client, registered_user):
    registered_user()
    for _ in range(5):
        post_login(client, password="wrong")
    response = post_login(client)  # correct password, but locked
    assert "_auth_user_id" not in client.session
    assert "محاولات" in response.content.decode()


def test_successful_login_resets_failures(client, registered_user):
    from masar.accounts.models import LoginAttempt

    registered_user()
    post_login(client, password="wrong")
    post_login(client)
    assert not LoginAttempt.objects.filter(key="email:user@example.com").exists()


def test_login_provider_down_shows_friendly_error(client, registered_user, fake_auth):
    registered_user()
    fake_auth.available = False
    response = post_login(client)
    assert response.status_code == 200
    assert "غير متاحة مؤقتًا" in response.content.decode()
    event = AuditEvent.objects.get(action=AuditAction.LOGIN_FAILED)
    assert event.changes["reason"] == "unavailable"


def test_login_form_requires_fields(client, fake_auth):
    response = client.post(LOGIN, {"email": "", "password": ""})
    assert response.status_code == 200
    assert "_auth_user_id" not in client.session


def test_authenticated_user_visiting_login_is_redirected(logged_in_client):
    assert logged_in_client.get(LOGIN).url == "/ar/"


def test_logout_requires_post_and_audits(logged_in_client):
    url = reverse("accounts:logout")
    assert logged_in_client.get(url).status_code == 405
    response = logged_in_client.post(url)
    assert response.status_code == 302
    assert "_auth_user_id" not in logged_in_client.session
    assert AuditEvent.objects.filter(action=AuditAction.LOGOUT).count() == 1


def test_deactivated_user_session_is_rejected(logged_in_client):
    user = logged_in_client.user
    user.is_active = False
    user.save()
    assert logged_in_client.get("/ar/").status_code == 302


def test_app_shell_shows_user_menu(logged_in_client):
    html = logged_in_client.get("/ar/").content.decode()
    assert "viewer@example.com" in html
    assert reverse("accounts:logout") in html
