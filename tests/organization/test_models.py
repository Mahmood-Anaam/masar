"""Organization profile, units and bilingual labels (ORG-01..03, I18N-03)."""

import pytest
from django.utils import translation

from masar.core.labels import bilingual
from masar.organization.models import OrganizationProfile, OrgUnit

pytestmark = pytest.mark.django_db


def test_profile_singleton_starts_empty_and_is_idempotent():
    first = OrganizationProfile.get()
    second = OrganizationProfile.get()
    assert first.pk == second.pk
    assert OrganizationProfile.objects.count() == 1
    assert first.name_ar == "" and first.name_en == "" and first.logo is None
    assert first.default_language == "ar"


@pytest.mark.parametrize(
    ("language", "ar", "en", "expected"),
    [
        ("ar", "الهيئة", "Authority", "الهيئة"),
        ("en", "الهيئة", "Authority", "Authority"),
        ("en", "الهيئة", "", "الهيئة"),
        ("ar", "", "Authority", "Authority"),
        ("ar", "", "", ""),
    ],
)
def test_bilingual_prefers_current_language_and_falls_back(language, ar, en, expected):
    unit = OrgUnit(code="x", name_ar=ar, name_en=en)
    with translation.override(language):
        assert bilingual(unit, "name") == expected


def test_unit_str_uses_label_and_code_as_last_resort():
    with translation.override("en"):
        assert str(OrgUnit(code="FIN", name_ar="المالية", name_en="Finance")) == "Finance"
        assert str(OrgUnit(code="FIN")) == "FIN"


def test_unit_ancestors_and_depth():
    root = OrgUnit.objects.create(code="ROOT", name_en="Root")
    child = OrgUnit.objects.create(code="CHILD", name_en="Child", parent=root)
    leaf = OrgUnit.objects.create(code="LEAF", name_en="Leaf", parent=child)
    assert leaf.ancestors() == [child, root]
    assert (root.depth, child.depth, leaf.depth) == (0, 1, 2)


def test_user_unit_is_optional(make_user):
    user = make_user("a@example.com")
    assert user.org_unit is None
    unit = OrgUnit.objects.create(code="IT", name_en="IT")
    user.org_unit = unit
    user.save()
    assert unit.members.get() == user
