"""Forgot/reset password, invitation acceptance and change password (AUTH-02..04)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from masar.audit.models import AuditAction, AuditEvent

from ..conftest import PASSWORD

pytestmark = pytest.mark.django_db

FORGOT = "/ar/auth/forgot-password/"
SET = "/ar/auth/set-password/"
CHANGE = "/ar/auth/change-password/"
NEW = "Brand-new-pass-77"
SENT_MSG = "إذا كان البريد مسجلًا"


@pytest.fixture(autouse=True)
def site_url(settings):
    settings.MASAR_SITE_URL = "https://masar.example"


# --- forgot password --------------------------------------------------------------------------


def test_forgot_password_sends_reset_with_confirm_redirect(client, registered_user, fake_auth):
    registered_user()
    response = client.post(FORGOT, {"email": "User@Example.com"})
    assert response.status_code == 200 and SENT_MSG in response.content.decode()
    email = fake_auth.sent_emails[-1]
    assert email["type"] == "recovery" and email["email"] == "user@example.com"
    assert email["redirect_to"] == "https://masar.example/auth/confirm"
    event = AuditEvent.objects.get(action=AuditAction.PASSWORD_RESET_REQUESTED)
    assert "user@example.com" not in str(event.changes)


def test_forgot_password_same_message_for_unknown_email(client, fake_auth):
    response = client.post(FORGOT, {"email": "nobody@example.com"})
    assert SENT_MSG in response.content.decode()
    assert fake_auth.sent_emails == []


def test_forgot_password_not_sent_for_inactive_user(client, registered_user, fake_auth):
    registered_user(active=False)
    response = client.post(FORGOT, {"email": "user@example.com"})
    assert SENT_MSG in response.content.decode()
    assert fake_auth.sent_emails == []


def test_forgot_password_provider_down(client, registered_user, fake_auth):
    registered_user()
    fake_auth.available = False
    assert "غير متاحة مؤقتًا" in client.post(FORGOT, {"email": "user@example.com"}).content.decode()


def test_login_page_links_to_forgot_password(client, fake_auth):
    assert FORGOT in client.get("/ar/auth/login/").content.decode()


# --- confirm link ------------------------------------------------------------------------------


def recovery_token(client, fake_auth, registered_user, **user_kwargs):
    user = registered_user(**user_kwargs)
    client.post(FORGOT, {"email": user.email})
    return user, fake_auth.sent_emails[-1]["token_hash"]


def test_confirm_valid_recovery_redirects_to_set_password(client, fake_auth, registered_user):
    _, token = recovery_token(client, fake_auth, registered_user)
    response = client.get(f"/auth/confirm?token_hash={token}&type=recovery")
    assert response.status_code == 302 and response.url == SET
    assert client.session["masar_pending_password"]["purpose"] == "recovery"


def test_confirm_redirects_in_users_language(client, fake_auth, registered_user):
    _, token = recovery_token(client, fake_auth, registered_user, language="en")
    assert client.get(f"/auth/confirm?token_hash={token}&type=recovery").url == (
        "/en/auth/set-password/"
    )


@pytest.mark.parametrize(
    "query",
    ["?token_hash=bogus&type=recovery", "?type=recovery", "?token_hash=x", "",
     "?token_hash=x&type=magiclink"],
)  # fmt: skip
def test_confirm_invalid_or_incomplete_link(client, fake_auth, query):
    response = client.get(f"/auth/confirm{query}")
    assert response.status_code == 400
    assert "masar_pending_password" not in client.session
    assert "/auth/forgot-password/" in response.content.decode()


def test_confirm_for_inactive_user_rejected(client, fake_auth, registered_user):
    user, token = recovery_token(client, fake_auth, registered_user)
    user.is_active = False
    user.save()
    response = client.get(f"/auth/confirm?token_hash={token}&type=recovery")
    assert response.status_code == 400
    assert "masar_pending_password" not in client.session


def test_confirm_is_public_and_not_language_prefixed(client, fake_auth):
    assert client.get("/auth/confirm").status_code == 400  # not a login redirect


# --- set password -----------------------------------------------------------------------------


def start_recovery(client, fake_auth, registered_user, **kwargs):
    user, token = recovery_token(client, fake_auth, registered_user, **kwargs)
    client.get(f"/auth/confirm?token_hash={token}&type=recovery")
    return user


def test_set_password_requires_pending_state(client, fake_auth):
    response = client.get(SET)
    assert response.status_code == 302 and response.url == FORGOT


def test_set_password_expired_pending_state(client, fake_auth, registered_user):
    start_recovery(client, fake_auth, registered_user)
    session = client.session
    pending = session["masar_pending_password"]
    pending["expires"] = (timezone.now() - timedelta(seconds=1)).isoformat()
    session["masar_pending_password"] = pending
    session.save()
    response = client.post(SET, {"password1": NEW, "password2": NEW})
    assert response.status_code == 302 and response.url == FORGOT


def test_set_password_success_signs_in_and_clears_token(client, fake_auth, registered_user):
    user = start_recovery(client, fake_auth, registered_user)
    response = client.post(SET, {"password1": NEW, "password2": NEW})
    assert response.status_code == 302 and response.url == "/ar/"
    assert int(client.session["_auth_user_id"]) == user.pk
    assert "masar_pending_password" not in client.session
    assert fake_auth.sign_in("user@example.com", NEW).user_id == user.supabase_uid
    assert AuditEvent.objects.filter(action=AuditAction.PASSWORD_SET, actor=user).exists()


@pytest.mark.parametrize(
    ("p1", "p2", "message"),
    [
        (NEW, NEW + "x", "غير متطابقتين"),
        ("short1", "short1", "12"),
        ("onlyletterspassword", "onlyletterspassword", "رقم"),
        ("123456789012345", "123456789012345", "حرف"),
    ],
)
def test_set_password_rules(client, fake_auth, registered_user, p1, p2, message):
    start_recovery(client, fake_auth, registered_user)
    response = client.post(SET, {"password1": p1, "password2": p2})
    assert response.status_code == 200
    assert message in response.content.decode()
    assert "_auth_user_id" not in client.session


def test_pending_token_never_rendered_in_html(client, fake_auth, registered_user):
    start_recovery(client, fake_auth, registered_user)
    token = client.session["masar_pending_password"]["access_token"]
    assert token not in client.get(SET).content.decode()


def test_invitation_acceptance_links_uid(client, fake_auth, make_user):
    user = make_user("invitee@example.com")
    uid = fake_auth.invite("invitee@example.com", "https://masar.example/auth/confirm", {})
    token = fake_auth.sent_emails[-1]["token_hash"]
    assert client.get(f"/auth/confirm?token_hash={token}&type=invite").url == SET
    client.post(SET, {"password1": NEW, "password2": NEW})
    user.refresh_from_db()
    assert user.supabase_uid == uid
    assert int(client.session["_auth_user_id"]) == user.pk


def test_set_password_provider_rejects_session(client, fake_auth, registered_user):
    start_recovery(client, fake_auth, registered_user)
    fake_auth._sessions.clear()  # Supabase session expired meanwhile
    response = client.post(SET, {"password1": NEW, "password2": NEW})
    assert response.status_code == 302 and response.url == FORGOT


# --- change password --------------------------------------------------------------------------


def login(client, registered_user):
    user = registered_user()
    client.post("/ar/auth/login/", {"email": user.email, "password": PASSWORD})
    return user


def test_change_password_requires_login(client):
    assert client.get(CHANGE).status_code == 302


def test_change_password_wrong_current(client, fake_auth, registered_user):
    login(client, registered_user)
    response = client.post(
        CHANGE, {"current_password": "wrong", "password1": NEW, "password2": NEW}
    )
    assert response.status_code == 200
    assert "كلمة المرور الحالية غير صحيحة" in response.content.decode()


def test_change_password_success_audits(client, fake_auth, registered_user):
    user = login(client, registered_user)
    response = client.post(
        CHANGE, {"current_password": PASSWORD, "password1": NEW, "password2": NEW}
    )
    assert response.status_code == 302
    assert fake_auth.sign_in(user.email, NEW)
    assert AuditEvent.objects.filter(action=AuditAction.PASSWORD_CHANGED, actor=user).exists()
