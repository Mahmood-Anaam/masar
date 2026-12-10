"""Organization settings pages, logo endpoint, header and middleware (ORG-01..02)."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone, translation

from masar.organization import services
from masar.organization.middleware import OrganizationMiddleware
from masar.organization.models import OrganizationProfile, OrgUnit

pytestmark = pytest.mark.django_db

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


@pytest.fixture
def admin_client(client, make_user):
    admin = make_user("admin@example.com", roles=("ADMIN",))
    client.force_login(admin)
    client.user = admin
    return client


def profile_post(**overrides):
    data = {"name_ar": "هيئة مسار", "name_en": "Masar Authority", "default_language": "ar",
            "time_zone": "Asia/Riyadh"}  # fmt: skip
    data.update(overrides)
    return data


def test_admin_updates_profile_with_logo(admin_client):
    url = reverse("organization:profile")
    assert admin_client.get(url).status_code == 200
    data = profile_post(logo=SimpleUploadedFile("logo.png", PNG, content_type="image/png"))
    response = admin_client.post(url, data)
    assert response.status_code == 302
    profile = OrganizationProfile.get()
    assert profile.name_en == "Masar Authority" and bytes(profile.logo) == PNG


def test_profile_shows_friendly_error_for_bad_logo(admin_client):
    data = profile_post(logo=SimpleUploadedFile("x.png", b"<svg/>", content_type="image/png"))
    response = admin_client.post(reverse("organization:profile"), data)
    assert response.status_code == 200
    assert OrganizationProfile.get().name_en == ""  # nothing saved
    assert "PNG" in response.content.decode()


@pytest.mark.parametrize("role", ["BCM", "OWNER", "TECH", "VIEWER"])
def test_non_admin_cannot_open_organization_settings(client, make_user, role):
    client.force_login(make_user(f"{role.lower()}@example.com", roles=(role,)))
    for name in ("organization:profile", "organization:unit_list", "organization:unit_create"):
        assert client.get(reverse(name)).status_code == 403
    assert client.post(reverse("organization:profile"), profile_post()).status_code == 403


def test_logo_endpoint(admin_client):
    url = reverse("organization_logo")
    assert admin_client.get(url).status_code == 404
    services.update_profile(
        admin_client.user, profile_post(), logo_file=SimpleUploadedFile("l.png", PNG)
    )
    response = admin_client.get(url)
    assert response.status_code == 200
    assert response["Content-Type"] == "image/png" and response.content == PNG
    assert response["X-Content-Type-Options"] == "nosniff"
    etag = response["ETag"]
    assert admin_client.get(url, HTTP_IF_NONE_MATCH=etag).status_code == 304


def test_header_shows_organization_name_in_each_language(admin_client):
    services.update_profile(admin_client.user, profile_post())
    assert "هيئة مسار" in admin_client.get("/ar/").content.decode()
    assert "Masar Authority" in admin_client.get("/en/").content.decode()


def test_unit_crud_through_pages(admin_client):
    response = admin_client.post(
        reverse("organization:unit_create"),
        {"code": "hq", "name_ar": "المقر", "name_en": "Headquarters", "is_active": "on"},
    )
    assert response.status_code == 302
    hq = OrgUnit.objects.get(code="HQ")
    admin_client.post(
        reverse("organization:unit_create"),
        {"code": "FIN", "name_ar": "المالية", "name_en": "", "parent": hq.pk, "is_active": "on"},
    )
    with translation.override("ar"):
        page = admin_client.get(reverse("organization:unit_list")).content.decode()
    assert "المقر" in page and "المالية" in page
    fin = OrgUnit.objects.get(code="FIN")
    response = admin_client.post(
        reverse("organization:unit_edit", args=[fin.pk]),
        {"code": "FIN", "name_ar": "الإدارة المالية", "name_en": "Finance", "parent": hq.pk},
    )
    assert response.status_code == 302
    fin.refresh_from_db()
    assert fin.name_en == "Finance" and fin.is_active is False  # unchecked box
    response = admin_client.post(reverse("organization:unit_delete", args=[hq.pk]), follow=True)
    assert OrgUnit.objects.filter(code="HQ").exists()  # has a child
    assert response.status_code == 200
    admin_client.post(reverse("organization:unit_delete", args=[fin.pk]))
    assert not OrgUnit.objects.filter(code="FIN").exists()


def test_unit_form_refuses_cycle_and_duplicate(admin_client):
    root = OrgUnit.objects.create(code="ROOT", name_en="Root")
    child = OrgUnit.objects.create(code="CHILD", name_en="Child", parent=root)
    response = admin_client.post(
        reverse("organization:unit_edit", args=[root.pk]),
        {"code": "ROOT", "name_ar": "", "name_en": "Root", "parent": child.pk, "is_active": "on"},
    )
    assert response.status_code == 200
    root.refresh_from_db()
    assert root.parent is None
    response = admin_client.post(
        reverse("organization:unit_create"),
        {"code": "root", "name_ar": "", "name_en": "Again", "is_active": "on"},
    )
    assert response.status_code == 200 and OrgUnit.objects.count() == 2


def test_unit_form_requires_a_name(admin_client):
    response = admin_client.post(
        reverse("organization:unit_create"), {"code": "X", "name_ar": "", "name_en": ""}
    )
    assert response.status_code == 200 and not OrgUnit.objects.exists()


def test_middleware_activates_profile_time_zone_and_default_language():
    profile = OrganizationProfile.get()
    profile.time_zone, profile.default_language = "Europe/London", "en"
    profile.save()
    seen = {}

    def view(request):
        seen["tz"] = timezone.get_current_timezone_name()
        seen["accept"] = request.META.get("HTTP_ACCEPT_LANGUAGE")
        return None

    request = RequestFactory().get("/", HTTP_ACCEPT_LANGUAGE="ar")
    OrganizationMiddleware(view)(request)
    assert seen == {"tz": "Europe/London", "accept": "en"}
    request = RequestFactory().get("/", HTTP_ACCEPT_LANGUAGE="ar")
    request.COOKIES["django_language"] = "ar"
    OrganizationMiddleware(view)(request)
    assert seen["accept"] == "ar"  # an explicit choice wins


def test_root_redirects_to_organization_default_language(client):
    profile = OrganizationProfile.get()
    profile.default_language = "en"
    profile.save()
    response = client.get("/", HTTP_ACCEPT_LANGUAGE="ar")
    assert response.status_code == 302 and response["Location"].startswith("/en/")


def test_profile_requires_a_name_in_one_language(admin_client):
    response = admin_client.post(
        reverse("organization:profile"), profile_post(name_ar="", name_en="")
    )
    assert response.status_code == 200
    assert OrganizationProfile.get().updated_by is None


def test_middleware_ignores_an_invalid_stored_time_zone():
    profile = OrganizationProfile.get()
    profile.time_zone = "Not/AZone"
    profile.save()
    seen = {}

    def view(request):
        seen["tz"] = timezone.get_current_timezone_name()

    OrganizationMiddleware(view)(RequestFactory().get("/"))
    assert seen["tz"] == timezone.get_default_timezone_name()


def test_cached_profile_survives_database_errors(monkeypatch):
    from django.db import DatabaseError

    from masar.organization import models

    def broken(cls):
        raise DatabaseError("down")

    monkeypatch.setattr(models.OrganizationProfile, "get", classmethod(broken))
    profile = models.cached_profile()
    assert profile.pk is None and profile.display_name == ""
