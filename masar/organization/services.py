"""Organization use cases: profile, logo and units. Each change is authorized, runs in one
transaction and writes one audit record (AUD-01)."""

from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from masar.audit.models import AuditAction
from masar.audit.services import record
from masar.core.permissions import Action, can

from .models import OrganizationProfile, OrgUnit

LOGO_MAX_BYTES = 512 * 1024

# Raster formats recognised by their file signature. SVG is refused: it can carry script.
_LOGO_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)


class OrganizationError(Exception):
    """``code``: time_zone, logo_type, logo_size, duplicate_code, cycle, in_use."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _require(actor) -> None:
    if not can(actor, Action.MANAGE_ORGANIZATION):
        raise PermissionDenied


def logo_content_type(content: bytes) -> str | None:
    for signature, content_type in _LOGO_SIGNATURES:
        if content.startswith(signature):
            return content_type
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    return None


def _read_logo(upload) -> tuple[bytes, str]:
    if upload.size > LOGO_MAX_BYTES:
        raise OrganizationError("logo_size")
    content = upload.read()
    if len(content) > LOGO_MAX_BYTES:
        raise OrganizationError("logo_size")
    content_type = logo_content_type(content)
    if content_type is None:
        raise OrganizationError("logo_type")
    return content, content_type


def _validate_time_zone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise OrganizationError("time_zone") from None
    return name


_PROFILE_FIELDS = ("name_ar", "name_en", "default_language", "time_zone")


def _profile_snapshot(profile: OrganizationProfile) -> dict:
    data = {field: getattr(profile, field) for field in _PROFILE_FIELDS}
    data["has_logo"] = profile.has_logo
    return data


def update_profile(
    actor, data: dict, *, logo_file=None, remove_logo: bool = False, request=None
) -> OrganizationProfile:
    _require(actor)
    _validate_time_zone(data["time_zone"])
    logo = _read_logo(logo_file) if logo_file is not None else None
    with transaction.atomic():
        profile = OrganizationProfile.objects.select_for_update().get(
            pk=OrganizationProfile.get().pk
        )
        before = _profile_snapshot(profile)
        for field in _PROFILE_FIELDS:
            value = data[field]
            setattr(profile, field, value.strip() if field.startswith("name") else value)
        if logo is not None:
            profile.logo, profile.logo_content_type = logo
            profile.logo_updated_at = timezone.now()
        elif remove_logo:
            profile.logo, profile.logo_content_type = None, ""
            profile.logo_updated_at = timezone.now()
        profile.updated_by = actor
        profile.save()
        record(
            AuditAction.ORG_PROFILE_UPDATED,
            actor=actor,
            obj=profile,
            changes={"before": before, "after": _profile_snapshot(profile)},
            request=request,
        )
    return profile


# --- Units ------------------------------------------------------------------------------


def _unit_snapshot(unit: OrgUnit) -> dict:
    return {
        "code": unit.code,
        "name_ar": unit.name_ar,
        "name_en": unit.name_en,
        "parent": unit.parent.code if unit.parent_id else None,
        "is_active": unit.is_active,
    }


def _apply_unit(unit: OrgUnit, data: dict) -> None:
    code = data["code"].strip().upper()
    duplicate = OrgUnit.objects.filter(code__iexact=code).exclude(pk=unit.pk).exists()
    if duplicate:
        raise OrganizationError("duplicate_code")
    parent = data.get("parent")
    if parent is not None and unit.pk is not None:
        if parent.pk == unit.pk or unit.pk in {a.pk for a in parent.ancestors()}:
            raise OrganizationError("cycle")
    unit.code = code
    unit.name_ar = data["name_ar"].strip()
    unit.name_en = data["name_en"].strip()
    unit.parent = parent
    unit.is_active = data.get("is_active", True)


def create_unit(actor, data: dict, request=None) -> OrgUnit:
    _require(actor)
    unit = OrgUnit(created_by=actor, updated_by=actor)
    _apply_unit(unit, data)
    with transaction.atomic():
        unit.save()
        record(
            AuditAction.ORG_UNIT_CREATED,
            actor=actor,
            obj=unit,
            changes={"after": _unit_snapshot(unit)},
            request=request,
        )
    return unit


def update_unit(actor, unit: OrgUnit, data: dict, request=None) -> OrgUnit:
    _require(actor)
    before = _unit_snapshot(unit)
    _apply_unit(unit, data)
    unit.updated_by = actor
    with transaction.atomic():
        unit.save()
        record(
            AuditAction.ORG_UNIT_UPDATED,
            actor=actor,
            obj=unit,
            changes={"before": before, "after": _unit_snapshot(unit)},
            request=request,
        )
    return unit


def delete_unit(actor, unit: OrgUnit, request=None) -> None:
    _require(actor)
    if unit.children.exists() or unit.members.exists():
        raise OrganizationError("in_use")
    with transaction.atomic():
        record(
            AuditAction.ORG_UNIT_DELETED,
            actor=actor,
            obj=unit,
            changes={"before": _unit_snapshot(unit)},
            request=request,
        )
        unit.delete()
