"""Organization services: profile, logo, units, audit (ORG-01..02, AUD-01)."""

import pytest
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile

from masar.audit.models import AuditAction, AuditEvent
from masar.organization import services
from masar.organization.models import OrganizationProfile, OrgUnit

pytestmark = pytest.mark.django_db

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 64


@pytest.fixture
def admin(make_user):
    return make_user("admin@example.com", roles=("ADMIN",))


def profile_data(**overrides):
    data = {"name_ar": "هيئة مسار", "name_en": "Masar Authority", "default_language": "ar",
            "time_zone": "Asia/Riyadh"}  # fmt: skip
    data.update(overrides)
    return data


def test_update_profile_saves_and_audits(admin):
    profile = services.update_profile(admin, profile_data())
    assert profile.name_en == "Masar Authority" and profile.updated_by == admin
    event = AuditEvent.objects.get(action=AuditAction.ORG_PROFILE_UPDATED)
    assert event.changes["after"]["name_ar"] == "هيئة مسار"
    assert event.changes["before"]["name_ar"] == ""


def test_update_profile_requires_admin(make_user):
    with pytest.raises(PermissionDenied):
        services.update_profile(make_user("bcm@example.com", roles=("BCM",)), profile_data())


def test_unknown_time_zone_rejected(admin):
    with pytest.raises(services.OrganizationError) as error:
        services.update_profile(admin, profile_data(time_zone="Mars/Olympus"))
    assert error.value.code == "time_zone"


@pytest.mark.parametrize(
    ("content", "content_type"),
    [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")],
)
def test_logo_accepted_by_signature(admin, content, content_type):
    upload = SimpleUploadedFile("logo.bin", content, content_type="application/octet-stream")
    profile = services.update_profile(admin, profile_data(), logo_file=upload)
    assert bytes(profile.logo) == content
    assert profile.logo_content_type == content_type
    assert profile.logo_updated_at is not None


@pytest.mark.parametrize(
    "content",
    [b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', b"MZ\x90\x00"],
)
def test_logo_rejected_when_not_a_raster_image(admin, content):
    upload = SimpleUploadedFile("logo.png", content, content_type="image/png")
    with pytest.raises(services.OrganizationError) as error:
        services.update_profile(admin, profile_data(), logo_file=upload)
    assert error.value.code == "logo_type"
    assert OrganizationProfile.get().logo is None


def test_logo_rejected_when_too_large(admin):
    upload = SimpleUploadedFile("logo.png", PNG + b"\x00" * services.LOGO_MAX_BYTES)
    with pytest.raises(services.OrganizationError) as error:
        services.update_profile(admin, profile_data(), logo_file=upload)
    assert error.value.code == "logo_size"


def test_logo_can_be_removed(admin):
    services.update_profile(admin, profile_data(), logo_file=SimpleUploadedFile("l.png", PNG))
    profile = services.update_profile(admin, profile_data(), remove_logo=True)
    assert profile.logo is None and profile.logo_content_type == ""


def unit_data(code="FIN", parent=None, **overrides):
    data = {"code": code, "name_ar": "المالية", "name_en": "Finance", "parent": parent,
            "is_active": True}  # fmt: skip
    data.update(overrides)
    return data


def test_create_update_delete_unit_are_audited(admin):
    unit = services.create_unit(admin, unit_data())
    assert unit.created_by == admin
    services.update_unit(admin, unit, unit_data(name_en="Finance & Budget"))
    services.delete_unit(admin, unit)
    assert not OrgUnit.objects.exists()
    actions = list(AuditEvent.objects.order_by("id").values_list("action", flat=True))
    assert actions == [
        AuditAction.ORG_UNIT_CREATED,
        AuditAction.ORG_UNIT_UPDATED,
        AuditAction.ORG_UNIT_DELETED,
    ]
    updated = AuditEvent.objects.get(action=AuditAction.ORG_UNIT_UPDATED)
    assert updated.changes["after"]["name_en"] == "Finance & Budget"


def test_unit_code_is_normalized_and_unique(admin):
    unit = services.create_unit(admin, unit_data(code=" fin "))
    assert unit.code == "FIN"
    with pytest.raises(services.OrganizationError) as error:
        services.create_unit(admin, unit_data(code="Fin"))
    assert error.value.code == "duplicate_code"


@pytest.mark.parametrize("target", ["self", "grandchild"])
def test_unit_cycle_refused(admin, target):
    root = services.create_unit(admin, unit_data("ROOT"))
    child = services.create_unit(admin, unit_data("CHILD", parent=root))
    grandchild = services.create_unit(admin, unit_data("GRAND", parent=child))
    new_parent = root if target == "self" else grandchild
    with pytest.raises(services.OrganizationError) as error:
        services.update_unit(admin, root, unit_data("ROOT", parent=new_parent))
    assert error.value.code == "cycle"


def test_delete_refused_when_unit_has_children_or_members(admin, make_user):
    root = services.create_unit(admin, unit_data("ROOT"))
    child = services.create_unit(admin, unit_data("CHILD", parent=root))
    with pytest.raises(services.OrganizationError) as error:
        services.delete_unit(admin, root)
    assert error.value.code == "in_use"
    member = make_user("m@example.com")
    member.org_unit = child
    member.save()
    with pytest.raises(services.OrganizationError):
        services.delete_unit(admin, child)
    assert OrgUnit.objects.count() == 2


def test_unit_services_require_admin(make_user):
    with pytest.raises(PermissionDenied):
        services.create_unit(make_user("v@example.com"), unit_data())
