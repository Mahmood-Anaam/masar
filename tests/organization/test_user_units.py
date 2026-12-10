"""Users are assigned to units (USR-01) and administrators see a setup checklist (ORG-03)."""

import pytest
from django.urls import reverse
from django.utils import translation

from masar.accounts.models import User
from masar.audit.models import AuditAction, AuditEvent
from masar.organization.models import OrganizationProfile, OrgUnit
from masar.organization.setup import setup_status

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client(client, make_user, fake_auth):
    admin = make_user("admin@example.com", roles=("ADMIN",))
    client.force_login(admin)
    client.user = admin
    return client


@pytest.fixture
def units(db):
    active = OrgUnit.objects.create(code="FIN", name_ar="المالية", name_en="Finance")
    inactive = OrgUnit.objects.create(code="OLD", name_en="Old unit", is_active=False)
    return active, inactive


def test_invite_with_unit(admin_client, units):
    finance, _ = units
    response = admin_client.post(
        reverse("accounts:user_invite"),
        {"email": "new@example.com", "full_name": "", "preferred_language": "ar",
         "roles": ["OWNER"], "org_unit": finance.pk},
    )  # fmt: skip
    assert response.status_code == 302
    assert User.objects.get(email="new@example.com").org_unit == finance
    event = AuditEvent.objects.get(action=AuditAction.USER_INVITED)
    assert event.changes["org_unit"] == "FIN"


def test_inactive_unit_not_offered_unless_already_assigned(admin_client, units, make_user):
    finance, old = units
    page = admin_client.get(reverse("accounts:user_invite")).content.decode()
    assert f'value="{finance.pk}"' in page and f'value="{old.pk}"' not in page
    member = make_user("member@example.com", roles=("VIEWER",))
    member.org_unit = old
    member.save()
    page = admin_client.get(reverse("accounts:user_edit", args=[member.pk])).content.decode()
    assert f'value="{old.pk}"' in page  # keeps the current assignment selectable


def test_edit_changes_unit_and_audits(admin_client, units, make_user):
    finance, _ = units
    member = make_user("member@example.com", roles=("VIEWER",))
    response = admin_client.post(
        reverse("accounts:user_edit", args=[member.pk]),
        {"full_name": "", "preferred_language": "ar", "roles": ["VIEWER"],
         "org_unit": finance.pk},
    )  # fmt: skip
    assert response.status_code == 302
    member.refresh_from_db()
    assert member.org_unit == finance
    event = AuditEvent.objects.get(action=AuditAction.USER_UPDATED)
    assert event.changes["before"]["org_unit"] is None
    assert event.changes["after"]["org_unit"] == "FIN"


def test_update_without_unit_argument_keeps_it(units, make_user):
    from masar.accounts import services

    finance, _ = units
    admin = make_user("admin2@example.com", roles=("ADMIN",))
    member = make_user("member@example.com", roles=("VIEWER",))
    member.org_unit = finance
    member.save()
    services.update_user(admin, member, full_name="X", roles={"VIEWER"}, language="ar")
    member.refresh_from_db()
    assert member.org_unit == finance


def test_user_list_filters_by_unit(admin_client, units, make_user):
    finance, _ = units
    member = make_user("in-finance@example.com", roles=("VIEWER",))
    member.org_unit = finance
    member.save()
    make_user("elsewhere@example.com", roles=("VIEWER",))
    with translation.override("en"):
        page = admin_client.get(reverse("accounts:user_list"), {"unit": finance.pk})
    content = page.content.decode()
    assert "in-finance@example.com" in content and "elsewhere@example.com" not in content
    assert "Finance" in content


def test_setup_status_steps(make_user, admin_client):
    steps = {step.key: step.done for step in setup_status()}
    assert steps == {"profile": False, "units": False, "configuration": False, "users": False}
    profile = OrganizationProfile.get()
    profile.name_ar = "هيئة"
    profile.save()
    OrgUnit.objects.create(code="HQ", name_en="HQ")
    make_user("colleague@example.com", roles=("BCM",))
    steps = {step.key: step.done for step in setup_status()}
    assert steps == {"profile": True, "units": True, "configuration": False, "users": True}


def test_checklist_only_for_admins(admin_client, client, make_user):
    with translation.override("en"):
        assert "Set up your organization" in admin_client.get(reverse("core:home")).content.decode()
        viewer = make_user("v@example.com", roles=("VIEWER",))
        client.force_login(viewer)
        assert "Set up your organization" not in client.get(reverse("core:home")).content.decode()
