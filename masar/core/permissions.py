"""Single authorization policy for Masar (design §7).

Every view, template and service asks ``can(user, action, obj)``. Later milestones add actions
(services, assessments, systems…) and object-level rules here, in one place.
"""

from __future__ import annotations

from enum import StrEnum
from functools import wraps

from django.core.exceptions import PermissionDenied
from django.db import models
from django.utils.translation import gettext_lazy as _


class Role(models.TextChoices):
    ADMIN = "ADMIN", _("System administrator")
    BCM = "BCM", _("Continuity manager")
    OWNER = "OWNER", _("Service owner")
    TECH = "TECH", _("Technical team")
    VIEWER = "VIEWER", _("Decision maker (read-only)")


class Action(StrEnum):
    MANAGE_USERS = "manage_users"
    MANAGE_ORGANIZATION = "manage_organization"
    VIEW_AUDIT_LOG = "view_audit_log"
    MANAGE_CONFIGURATION = "manage_configuration"
    VIEW_CONFIGURATION = "view_configuration"
    VIEW_RESULTS = "view_results"


_ALL_ROLES = frozenset(Role.values)

POLICY: dict[Action, frozenset[str]] = {
    Action.MANAGE_USERS: frozenset({Role.ADMIN}),
    Action.MANAGE_ORGANIZATION: frozenset({Role.ADMIN}),
    Action.VIEW_AUDIT_LOG: frozenset({Role.ADMIN, Role.BCM}),
    Action.MANAGE_CONFIGURATION: frozenset({Role.ADMIN}),
    Action.VIEW_CONFIGURATION: _ALL_ROLES,
    Action.VIEW_RESULTS: _ALL_ROLES,
}


def can(user, action: Action, obj=None) -> bool:
    """Deny by default: anonymous and inactive users can do nothing."""
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return False
    if user.is_superuser:
        return True
    return bool(user.roles & POLICY[action])


def require(action: Action):
    """View decorator: 403 unless ``can(request.user, action)``."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not can(request.user, action):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


class PermissionRequiredMixin:
    """Class-based view counterpart of ``require``."""

    required_action: Action

    def dispatch(self, request, *args, **kwargs):
        if not can(request.user, self.required_action):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
