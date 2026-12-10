"""Role-based permission policy (design §7)."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.test import RequestFactory

from masar.accounts.models import User, UserRole
from masar.core.permissions import Action, Role, can, require

pytestmark = pytest.mark.django_db


def make_user(*roles, active=True, email=None):
    user = User.objects.create_user(email=email or f"{'-'.join(roles) or 'none'}@example.com")
    user.is_active = active
    user.save()
    for role in roles:
        UserRole.objects.create(user=user, role=role)
    return User.objects.get(pk=user.pk)


def test_user_roles_and_has_role():
    user = make_user(Role.BCM, Role.OWNER)
    assert user.roles == frozenset({"BCM", "OWNER"})
    assert user.has_role(Role.OWNER)
    assert user.has_role(Role.ADMIN, Role.BCM)
    assert not user.has_role(Role.ADMIN)


def test_role_assignment_unique():
    user = make_user(Role.VIEWER)
    with pytest.raises(IntegrityError):
        UserRole.objects.create(user=user, role=Role.VIEWER)


POLICY = {
    Action.MANAGE_USERS: {Role.ADMIN},
    Action.MANAGE_ORGANIZATION: {Role.ADMIN},
    Action.VIEW_AUDIT_LOG: {Role.ADMIN, Role.BCM},
    Action.MANAGE_CONFIGURATION: {Role.ADMIN},
    Action.VIEW_CONFIGURATION: set(Role),
    Action.VIEW_RESULTS: set(Role),
}


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("action", list(Action))
def test_policy_matrix(role, action):
    assert can(make_user(role), action) is (role in POLICY[action])


def test_anonymous_and_inactive_cannot():
    assert not can(AnonymousUser(), Action.VIEW_RESULTS)
    assert not can(make_user(Role.ADMIN, active=False), Action.MANAGE_USERS)


def test_user_without_roles_can_nothing():
    user = make_user()
    assert not any(can(user, action) for action in Action)


def test_multi_role_union():
    user = make_user(Role.VIEWER, Role.BCM)
    assert can(user, Action.VIEW_AUDIT_LOG)
    assert not can(user, Action.MANAGE_USERS)


def test_superuser_can_everything():
    admin = User.objects.create_superuser(email="root@example.com", password="x" * 12)
    assert all(can(admin, action) for action in Action)


def test_require_decorator_raises_permission_denied():
    @require(Action.MANAGE_USERS)
    def view(request):
        return "ok"

    request = RequestFactory().get("/")
    request.user = make_user(Role.VIEWER)
    with pytest.raises(PermissionDenied):
        view(request)
    request.user = make_user(Role.ADMIN, email="a@example.com")
    assert view(request) == "ok"


def test_role_labels_are_translatable():
    assert str(Role.BCM.label)
