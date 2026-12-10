"""Guided setup for a fresh installation (ORG-03, UC-01).

Completion is computed from the data, never stored, so it cannot drift (plan call 2).
"""

from __future__ import annotations

from dataclasses import dataclass

from django.apps import apps
from django.urls import NoReverseMatch, reverse
from django.utils.translation import gettext_lazy as _

from .models import OrganizationProfile, OrgUnit


@dataclass(frozen=True)
class SetupStep:
    key: str
    title: str
    done: bool
    url: str


def _url(name: str) -> str:
    try:
        return reverse(name)
    except NoReverseMatch:
        return ""


def _configuration_published() -> bool:
    if not apps.is_installed("masar.configuration"):
        return False
    from masar.configuration.models import ConfigVersion

    return ConfigVersion.objects.filter(status=ConfigVersion.Status.PUBLISHED).exists()


def setup_status() -> list[SetupStep]:
    from masar.accounts.models import User

    profile = OrganizationProfile.get()
    return [
        SetupStep("profile", _("Enter the organization profile"),
                  bool(profile.display_name), _url("organization:profile")),
        SetupStep("units", _("Add the organizational units"),
                  OrgUnit.objects.exists(), _url("organization:unit_list")),
        SetupStep("configuration", _("Publish the first TDRP configuration"),
                  _configuration_published(), _url("configuration:overview")),
        SetupStep("users", _("Invite the team"),
                  User.objects.filter(is_active=True).count() > 1, _url("accounts:user_list")),
    ]  # fmt: skip


def setup_complete() -> bool:
    return all(step.done for step in setup_status())
