"""First administrator bootstrap (deployment §7)."""

from io import StringIO

import pytest
from django.core.management import call_command

from masar.accounts.models import User
from masar.audit.models import AuditAction, AuditEvent

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def site_url(settings):
    settings.MASAR_SITE_URL = "https://masar.example"


def run(**env):
    out = StringIO()
    call_command("bootstrap_admin", stdout=out, **env)
    return out.getvalue()


def test_bootstrap_invites_first_admin(settings, fake_auth, monkeypatch):
    settings.MASAR_SITE_URL = "https://masar.example"
    monkeypatch.setenv("MASAR_BOOTSTRAP_ADMIN_EMAIL", "Owner@Example.com")
    monkeypatch.setenv("MASAR_BOOTSTRAP_ADMIN_NAME", "مسؤول مسار")
    output = run()
    user = User.objects.get(email="owner@example.com")
    assert user.roles == frozenset({"ADMIN"}) and user.full_name == "مسؤول مسار"
    assert fake_auth.sent_emails[-1]["redirect_to"] == "https://masar.example/auth/confirm"
    assert AuditEvent.objects.filter(action=AuditAction.USER_INVITED).exists()
    assert "owner@example.com" in output


def test_bootstrap_noop_when_admin_exists(fake_auth, make_user, monkeypatch):
    make_user("existing@example.com", roles=("ADMIN",))
    monkeypatch.setenv("MASAR_BOOTSTRAP_ADMIN_EMAIL", "other@example.com")
    run()
    assert not User.objects.filter(email="other@example.com").exists()
    assert fake_auth.sent_emails == []


def test_bootstrap_noop_without_env(fake_auth, monkeypatch):
    monkeypatch.delenv("MASAR_BOOTSTRAP_ADMIN_EMAIL", raising=False)
    assert "skipped" in run().lower()
    assert not User.objects.exists()


def test_bootstrap_is_idempotent(fake_auth, monkeypatch):
    monkeypatch.setenv("MASAR_BOOTSTRAP_ADMIN_EMAIL", "owner@example.com")
    run()
    run()
    assert User.objects.filter(email="owner@example.com").count() == 1
    assert len(fake_auth.sent_emails) == 1


def test_bootstrap_promotes_existing_inactive_or_roleless_user_is_refused(
    fake_auth, make_user, monkeypatch
):
    make_user("owner@example.com", roles=("VIEWER",))
    monkeypatch.setenv("MASAR_BOOTSTRAP_ADMIN_EMAIL", "owner@example.com")
    output = run()
    assert "exists" in output.lower()
    assert not User.objects.get(email="owner@example.com").has_role("ADMIN")


def test_bootstrap_provider_down_does_not_fail_startup(fake_auth, monkeypatch):
    fake_auth.available = False
    monkeypatch.setenv("MASAR_BOOTSTRAP_ADMIN_EMAIL", "owner@example.com")
    output = run()  # must not raise: it runs before the web server starts
    assert "unavailable" in output.lower()
    assert not User.objects.exists()


def test_bootstrap_requires_site_url(settings, fake_auth, monkeypatch):
    settings.MASAR_SITE_URL = ""
    monkeypatch.setenv("MASAR_BOOTSTRAP_ADMIN_EMAIL", "owner@example.com")
    assert "masar_site_url" in run().lower()
    assert not User.objects.exists()


def test_bootstrap_invites_several_admins(fake_auth, monkeypatch):
    monkeypatch.setenv(
        "MASAR_BOOTSTRAP_ADMIN_EMAIL", " First@Example.com , second@example.com,first@example.com"
    )
    output = run()
    admins = User.objects.filter(role_assignments__role="ADMIN").order_by("email")
    assert [u.email for u in admins] == ["first@example.com", "second@example.com"]
    assert len(fake_auth.sent_emails) == 2
    assert "first@example.com" in output and "second@example.com" in output


def test_bootstrap_one_failure_does_not_stop_the_others(fake_auth, monkeypatch):
    fake_auth.add_user("taken@example.com", "Some-password-1")  # already in Supabase
    monkeypatch.setenv("MASAR_BOOTSTRAP_ADMIN_EMAIL", "taken@example.com,ok@example.com")
    run()
    assert list(User.objects.values_list("email", flat=True)) == ["ok@example.com"]
