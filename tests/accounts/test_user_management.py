"""Administrator user management and profile (USR-01..03, AUTH-03..05; Review Focus 5)."""

import pytest
from django.urls import reverse

from masar.accounts.models import User
from masar.audit.models import AuditAction, AuditEvent

pytestmark = pytest.mark.django_db
USERS = "/ar/users/"


@pytest.fixture(autouse=True)
def site_url(settings):
    settings.MASAR_SITE_URL = "https://masar.example"


@pytest.fixture
def admin_client(client, registered_user):
    admin = registered_user("admin@example.com", roles=("ADMIN",), full_name="المسؤول")
    client.force_login(admin)
    client.user = admin
    return client


def invite(client, email="new@example.com", roles=("OWNER",), name="سارة أحمد", language="ar"):
    return client.post(
        f"{USERS}invite/",
        {"email": email, "full_name": name, "roles": list(roles), "preferred_language": language},
    )


@pytest.mark.parametrize("role", ["BCM", "OWNER", "TECH", "VIEWER"])
def test_non_admin_gets_403_on_user_pages(client, make_user, role):
    user = make_user(f"{role.lower()}@example.com", roles=(role,))
    client.force_login(user)
    target = make_user("other@example.com")
    for url in (USERS, f"{USERS}invite/", f"{USERS}{target.pk}/edit/"):
        assert client.get(url).status_code == 403
    assert client.post(f"{USERS}{target.pk}/deactivate/").status_code == 403


def test_user_list_shows_users_and_roles(admin_client):
    html = admin_client.get(USERS).content.decode()
    assert "admin@example.com" in html and "مسؤول النظام" in html


def test_invite_creates_user_sends_invite_and_audits(admin_client, fake_auth):
    response = invite(admin_client)
    assert response.status_code == 302 and response.url == USERS
    user = User.objects.get(email="new@example.com")
    assert user.full_name == "سارة أحمد"
    assert user.roles == frozenset({"OWNER"})
    assert user.supabase_uid is not None
    sent = fake_auth.sent_emails[-1]
    assert sent["type"] == "invite" and sent["redirect_to"] == "https://masar.example/auth/confirm"
    event = AuditEvent.objects.get(action=AuditAction.USER_INVITED)
    assert event.actor == admin_client.user and event.object_id == str(user.pk)
    assert event.changes["roles"] == ["OWNER"]


def test_invite_duplicate_email_rejected(admin_client, fake_auth):
    invite(admin_client)
    response = invite(admin_client, email="NEW@example.com")
    assert response.status_code == 200
    assert User.objects.filter(email__iexact="new@example.com").count() == 1
    assert "مستخدم" in response.content.decode()


def test_invite_requires_a_role(admin_client, fake_auth):
    response = invite(admin_client, roles=())
    assert response.status_code == 200
    assert not User.objects.filter(email="new@example.com").exists()


def test_invite_provider_failure_rolls_back(admin_client, fake_auth):
    fake_auth.available = False
    response = invite(admin_client)
    assert response.status_code == 200
    assert "غير متاحة مؤقتًا" in response.content.decode()
    assert not User.objects.filter(email="new@example.com").exists()
    assert not AuditEvent.objects.filter(action=AuditAction.USER_INVITED).exists()


def test_invite_email_already_in_identity_service(admin_client, fake_auth):
    fake_auth.add_user("new@example.com", "Some-password-1")
    response = invite(admin_client)
    assert response.status_code == 200
    assert not User.objects.filter(email="new@example.com").exists()


def test_update_roles_audits_before_after(admin_client, make_user):
    user = make_user("u@example.com", roles=("VIEWER",))
    response = admin_client.post(
        f"{USERS}{user.pk}/edit/",
        {"full_name": "Updated", "roles": ["BCM", "OWNER"], "preferred_language": "en"},
    )
    assert response.status_code == 302
    user = User.objects.get(pk=user.pk)
    assert user.roles == frozenset({"BCM", "OWNER"})
    assert user.preferred_language == "en"
    event = AuditEvent.objects.get(action=AuditAction.USER_UPDATED)
    assert event.changes["before"]["roles"] == ["VIEWER"]
    assert event.changes["after"]["roles"] == ["BCM", "OWNER"]


def test_cannot_remove_last_admin_role(admin_client):
    admin = admin_client.user
    response = admin_client.post(
        f"{USERS}{admin.pk}/edit/",
        {"full_name": "x", "roles": ["VIEWER"], "preferred_language": "ar"},
    )
    assert response.status_code == 200
    assert "آخر مسؤول" in response.content.decode()
    assert User.objects.get(pk=admin.pk).has_role("ADMIN")


def test_can_remove_admin_role_when_another_admin_exists(admin_client, make_user):
    other = make_user("admin2@example.com", roles=("ADMIN",))
    response = admin_client.post(
        f"{USERS}{other.pk}/edit/", {"full_name": "", "roles": ["BCM"], "preferred_language": "ar"}
    )
    assert response.status_code == 302


def test_cannot_deactivate_last_admin(admin_client):
    admin = admin_client.user
    response = admin_client.post(f"{USERS}{admin.pk}/deactivate/", follow=True)
    assert "آخر مسؤول" in response.content.decode()
    assert User.objects.get(pk=admin.pk).is_active


def test_deactivate_bans_in_supabase_and_audits(admin_client, registered_user, fake_auth):
    user = registered_user("u@example.com", roles=("OWNER",))
    response = admin_client.post(f"{USERS}{user.pk}/deactivate/")
    assert response.status_code == 302
    assert not User.objects.get(pk=user.pk).is_active
    assert fake_auth.users["u@example.com"]["banned"] is True
    assert AuditEvent.objects.filter(action=AuditAction.USER_DEACTIVATED).exists()


def test_deactivate_requires_post(admin_client, make_user):
    user = make_user("u@example.com")
    assert admin_client.get(f"{USERS}{user.pk}/deactivate/").status_code == 405


def test_reactivate_unbans(admin_client, registered_user, fake_auth):
    user = registered_user("u@example.com", active=False)
    fake_auth.set_banned(user.supabase_uid, True)
    admin_client.post(f"{USERS}{user.pk}/reactivate/")
    assert User.objects.get(pk=user.pk).is_active
    assert fake_auth.users["u@example.com"]["banned"] is False
    assert AuditEvent.objects.filter(action=AuditAction.USER_REACTIVATED).exists()


def test_deactivate_provider_down_keeps_user_active(admin_client, registered_user, fake_auth):
    user = registered_user("u@example.com")
    fake_auth.available = False
    response = admin_client.post(f"{USERS}{user.pk}/deactivate/", follow=True)
    assert "غير متاحة مؤقتًا" in response.content.decode()
    assert User.objects.get(pk=user.pk).is_active


def test_resend_invite(admin_client, fake_auth):
    invite(admin_client)
    user = User.objects.get(email="new@example.com")
    count = len(fake_auth.sent_emails)
    response = admin_client.post(f"{USERS}{user.pk}/resend-invite/")
    assert response.status_code == 302
    assert len(fake_auth.sent_emails) == count + 1
    assert fake_auth.sent_emails[-1]["type"] == "invite"


def test_resend_invite_for_active_account_suggests_reset(admin_client, registered_user, fake_auth):
    user = registered_user("done@example.com")
    response = admin_client.post(f"{USERS}{user.pk}/resend-invite/", follow=True)
    assert "نسيت كلمة المرور" in response.content.decode()


@pytest.mark.parametrize(
    ("query", "present", "absent"),
    [
        ("?q=سارة", "sara@example.com", "omar@example.com"),
        ("?q=OMAR", "omar@example.com", "sara@example.com"),
        ("?role=TECH", "omar@example.com", "sara@example.com"),
        ("?status=inactive", "old@example.com", "sara@example.com"),
    ],
)
def test_user_list_search_and_filters(admin_client, make_user, query, present, absent):
    make_user("sara@example.com", full_name="سارة", roles=("OWNER",))
    make_user("omar@example.com", full_name="Omar", roles=("TECH",))
    make_user("old@example.com", full_name="Old", active=False)
    html = admin_client.get(USERS + query).content.decode()
    assert present in html and absent not in html


def test_users_nav_visible_only_to_admin(admin_client, make_user):
    from django.test import Client

    assert USERS in admin_client.get("/ar/").content.decode()
    viewer_client = Client()
    viewer_client.force_login(make_user("viewer2@example.com", roles=("VIEWER",)))
    assert USERS not in viewer_client.get("/ar/").content.decode()


def test_profile_updates_name_and_language(logged_in_client):
    response = logged_in_client.post(
        "/ar/profile/", {"full_name": "Viewer One", "preferred_language": "en"}
    )
    assert response.status_code == 302 and response.url == "/en/profile/"
    user = User.objects.get(pk=logged_in_client.user.pk)
    assert user.full_name == "Viewer One" and user.preferred_language == "en"


def test_profile_shows_roles(logged_in_client):
    assert "متخذ القرار" in logged_in_client.get(reverse("accounts:profile")).content.decode()
